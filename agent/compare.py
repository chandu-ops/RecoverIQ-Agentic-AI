"""CI comparison of saved evaluation reports, with a nonzero exit on regression."""
import json
import sys
from pathlib import Path

def compare(old: dict, new: dict) -> list[int]:
    def index(report: dict) -> dict:
        rows={r['id']:r for r in report['rows']}
        if len(rows)!=len(report['rows']) or not rows:
            raise ValueError("Expected unique case IDs and a nonempty evaluation")
        return rows
    a,b=index(old),index(new)
    if a.keys()!=b.keys() or any(a[i]['expected']!=b[i]['expected'] for i in a):
        raise ValueError("Use the same golden dataset for both runs")
    return [i for i in a if a[i]['actual']==a[i]['expected']!=b[i]['actual']]

if __name__=="__main__":
    baseline,candidate=[json.loads(Path(p).read_text()) for p in sys.argv[1:]]
    failures=compare(baseline,candidate)
    print(baseline['model'],'->',candidate['model'],'new failures:',failures)
    sys.exit(bool(failures))
