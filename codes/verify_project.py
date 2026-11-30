"""Check saved notebooks, derived artifacts and the verified CSV after execution."""
from pathlib import Path
import csv, hashlib, io, json, re
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import nbformat
from PIL import Image
from kickstarter import ROOT,FEATURES,FIGURES,REPORT_FIGURES,load_cleaned

notebooks={}
for name in ['01_data_prep.ipynb','02_analysis_and_prediction.ipynb']:
    n=nbformat.read(ROOT/'codes'/name,as_version=4)
    code=[c for c in n.cells if c.cell_type=='code']
    assert all(c.execution_count is not None for c in code),f'Unexecuted cells: {name}'
    assert not any(o.output_type=='error' for c in code for o in c.outputs),f'Saved errors: {name}'
    assert not any('%pip' in c.source for c in code)
    assert all(c.source.strip() for c in n.cells)
    images=sum('image/png' in o.get('data',{}) for c in code for o in c.outputs)
    notebooks[name]={'executed_code_cells':len(code),'inline_figures':images,'saved_errors':0}
assert notebooks['02_analysis_and_prediction.ipynb']['inline_figures']==6
assert sorted(p.name for p in (ROOT/'graph').iterdir())==sorted(FIGURES+REPORT_FIGURES)
for name in FIGURES+REPORT_FIGURES:
    with Image.open(ROOT/'graph'/name) as image:
        if name in REPORT_FIGURES:
            assert min(image.info.get('dpi',(0,0))) > 399, f'Report figure resolution: {name}'
        image.verify()
c=load_cleaned()
assert int(c.duration_days.gt(60).sum())==762
audit=json.loads((ROOT/'data/cohort_audit.json').read_text())
assert audit['cohort_rows']==len(c)==63075
csv_sha256=hashlib.sha256((ROOT/'data/kickstarter_cleaned_2024_2026.csv').read_bytes()).hexdigest()
assert audit['cleaned_csv_sha256']==csv_sha256=='b6c852abfce2d0dced78816e348edc59b3b919485f0401e123d7764a77fb3e2e'
assert audit['raw_observations']==2258203
assert audit['csv_parts']==721
assert audit['calendar_boundaries'][1]['deadline_on_or_after_next_jan1']==1506
metrics=json.loads((ROOT/'data/model_evaluation.json').read_text())
assert metrics['features']==FEATURES
assert metrics['selected_on_2025']=='Decision Tree'
assert metrics['evaluation_2026']['Logistic Regression']['confusion_matrix']==[[1503,2476],[795,12014]]
assert metrics['evaluation_2026']['Decision Tree']['confusion_matrix']==[[1495,2484],[871,11938]]
for model,expected in [('Always success',[76.3,0,0,0]),('Logistic Regression',[80.5,65.4,37.8,47.9]),('Decision Tree',[80.0,63.2,37.6,47.1])]:
    result=metrics['evaluation_2026'][model]
    actual=[round(100*result[k],1) for k in ['accuracy','failure_precision','failure_recall','failure_f1']]
    assert actual==expected,(model,actual,expected)
checks=json.loads((ROOT/'data/prediction_smoke_checks.json').read_text())
assert checks[0]['prediction']=='Reaches funding goal'
assert checks[1]['prediction']=='Misses funding goal'
assert checks[2]['rejected'] is True
assert len(checks[3]['cautions'])==2
# Verify the supplied template-based report without adding a PDF dependency to
# the notebook environment. The standard PDF has four explicit page objects.
report_dir=ROOT/'reports'
docx=report_dir/'DATA3125_Kickstarter_Final_Report.docx'
pdf=report_dir/'DATA3125_Kickstarter_Final_Report.pdf'
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
with ZipFile(docx) as package:
    document=ET.fromstring(package.read('word/document.xml'))
    assert len(document.findall('.//w:tbl',ns))==3
    assert len(document.findall('.//w:drawing',ns))==3
    text=' '.join(t.text or '' for t in document.findall('.//w:t',ns))
    assert '\u2014' not in text, 'Unexpected em dash in the final report'
    assert all(label in text for label in ['Abstract:', 'Keywords:', '762', 'Acknowledgment'])
    assert all(f'[{number}]' in text for number in range(1,7))
    assert len([n for n in package.namelist() if n.startswith('word/fonts/') and n.endswith('.ttf')])==4
    relationships=package.read('word/_rels/document.xml.rels').decode()
    assert 'https://github.com/Crient/data3125-kickstarter-analysis' in relationships
    assert '/commit/' not in relationships
pdf_bytes=pdf.read_bytes()
assert pdf_bytes.startswith(b'%PDF-') and b'%%EOF' in pdf_bytes[-1024:]
report_pages=len(re.findall(rb'/Type\s*/Page\b',pdf_bytes))
assert report_pages==4
# Raw example is a documented, literal subset, never the model's input.
sample_path=ROOT/'data/raw_snapshot_example_2026_01.csv'
sample_info=json.loads((ROOT/'data/raw_snapshot_example_2026_01.json').read_text())
assert hashlib.sha256(sample_path.read_bytes()).hexdigest()==sample_info['sample_sha256']
with sample_path.open(newline='',encoding='utf-8') as stream:
    reader=csv.DictReader(stream)
    assert reader.fieldnames==sample_info['fields']
    sample_rows=list(reader)
assert len(sample_rows)==sample_info['rows']==25
raw_archive=ROOT/'raw_snapshots'/sample_info['archive']
if raw_archive.is_file():
    selected=set(sample_info['data_row_numbers_1_based'])
    with ZipFile(raw_archive) as archive, archive.open(sample_info['csv_part']) as stream:
        source=csv.DictReader(io.TextIOWrapper(stream,encoding='utf-8',newline=''))
        original=[]
        for number,row in enumerate(source,1):
            if number in selected:
                original.append({field:row[field] for field in sample_info['fields']})
            if number>=max(selected): break
    assert original==sample_rows, 'Raw example differs from the source values or missingness'
for target in re.findall(r'\]\(([^)]+)\)',(ROOT/'README.md').read_text()):
    if not target.startswith(('https://','http://','#')):
        assert (ROOT/target.split('#')[0]).exists(), f'Broken README link: {target}'
# Ignore notebook bytes here: execution timing metadata can change on reruns.
paths=[ROOT/'data/kickstarter_cleaned_2024_2026.csv',*(ROOT/'graph'/name for name in FIGURES+REPORT_FIGURES),docx,pdf,sample_path]
verification={'cohort_unchanged':True,'raw_rebuild_matches_baseline':True,'notebooks':notebooks,'figure_count':6,
              'report_figure_count':3,'report_pages':report_pages,'report_native_tables':3,
              'retained_durations_over_60_days':762,'raw_example_rows':len(sample_rows),
              'metrics_match_prior_review':True,'prediction_cases_passed':4,
              'sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(ROOT/'data/verification.json').write_text(json.dumps(verification,indent=2)+chr(10))
print(json.dumps(verification,indent=2))
