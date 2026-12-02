from __future__ import annotations
import argparse, csv, sqlite3
from collections import defaultdict
from datetime import date
from pathlib import Path

KEY = ("as_of_date", "desk", "portfolio", "risk_type")
REQUIRED = {"as_of_date", "desk", "portfolio", "risk_type", "exposure_amount", "currency"}
LIMIT_REQUIRED = {"risk_type", "limit_amount", "owner", "escalation_contact"}

def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f: return list(csv.DictReader(f))
def write_csv(path, rows):
    if not rows: path.write_text("", encoding="utf-8"); return
    with path.open("w", newline="", encoding="utf-8") as f:
        w=csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def validate(rows, limits):
    checks=[]
    def add(name, ok, details): checks.append({"check_name":name,"status":"PASS" if ok else "FAIL","details":details})
    add("required_exposure_columns", bool(rows) and REQUIRED <= set(rows[0]), str(sorted(REQUIRED - (set(rows[0]) if rows else set()))))
    add("required_limit_columns", bool(limits) and LIMIT_REQUIRED <= set(limits[0]), str(sorted(LIMIT_REQUIRED - (set(limits[0]) if limits else set()))))
    if any(x["status"]=="FAIL" for x in checks): return checks
    dates=[]; vals=[]; keys=[]
    for r in rows:
        try: dates.append(bool(date.fromisoformat(r["as_of_date"])))
        except ValueError: dates.append(False)
        try: vals.append(float(r["exposure_amount"]))
        except ValueError: vals.append(None)
        keys.append(tuple(r[k] for k in KEY))
    add("valid_dates",all(dates),f"invalid={dates.count(False)}")
    add("valid_nonnegative_exposures",all(v is not None and v>=0 for v in vals),f"invalid={sum(v is None for v in vals)}, negative={sum(v is not None and v<0 for v in vals)}")
    add("unique_exposure_keys",len(keys)==len(set(keys)),f"duplicates={len(keys)-len(set(keys))}")
    dims=("desk","portfolio","risk_type","currency")
    add("complete_dimensions",all(all(r[d].strip() for d in dims) for r in rows),"required dimensions populated")
    try: good_limits=all(float(l["limit_amount"])>0 for l in limits)
    except ValueError: good_limits=False
    add("valid_positive_limits",good_limits,"limits must be numeric and greater than zero")
    missing=sorted({r["risk_type"] for r in rows}-{l["risk_type"] for l in limits})
    add("limit_coverage",not missing,f"unconfigured risk types={missing}")
    return checks

def run(input_path, limits_path, output, db_path):
    output.mkdir(parents=True,exist_ok=True); rows=read_csv(input_path); limits=read_csv(limits_path); checks=validate(rows,limits)
    write_csv(output/"qa_results.csv",checks)
    if any(c["status"]=="FAIL" for c in checks):
        write_csv(output/"rejected_exposures.csv",rows); raise ValueError("QA failed; see qa_results.csv")
    lm={x["risk_type"]:x for x in limits}; detail=[]
    for r in rows:
        x=dict(r); x["exposure_amount"]=float(r["exposure_amount"]); x["limit_amount"]=float(lm[r["risk_type"]]["limit_amount"]); x["utilization"]=x["exposure_amount"]/x["limit_amount"]; x["breach_flag"]=int(x["utilization"]>1); detail.append(x)
    groups=defaultdict(list)
    for x in detail: groups[(x["as_of_date"],x["risk_type"],x["currency"])].append(x)
    daily=[]
    for (dt,rt,cur),items in sorted(groups.items()):
        exposure=sum(i["exposure_amount"] for i in items); limit=items[0]["limit_amount"]
        daily.append({"as_of_date":dt,"risk_type":rt,"currency":cur,"exposure_amount":exposure,"limit_amount":limit,"breach_count":sum(i["breach_flag"] for i in items),"utilization":exposure/limit,"breach_flag":int(exposure/limit>1),"day_change":0.0})
    prior={}
    for x in daily:
        k=(x["risk_type"],x["currency"]); x["day_change"]=x["exposure_amount"]-prior.get(k,x["exposure_amount"]); prior[k]=x["exposure_amount"]
    weeks=defaultdict(list)
    for x in daily: weeks[(x["risk_type"],x["currency"],date.fromisoformat(x["as_of_date"]).isocalendar()[:2])].append(x)
    weekly=[]
    for (rt,cur,_),items in sorted(weeks.items()):
        last=items[-1]; weekly.append({"as_of_date":last["as_of_date"],"risk_type":rt,"currency":cur,"exposure_amount":last["exposure_amount"],"limit_amount":last["limit_amount"],"breach_count":sum(x["breach_flag"] for x in items),"utilization":last["utilization"],"breach_flag":last["breach_flag"]})
    escalations=[]
    for x in daily:
        if x["utilization"]>=.9:
            escalations.append({**{k:x[k] for k in ("as_of_date","risk_type","exposure_amount","limit_amount","utilization")},"severity":"CRITICAL" if x["utilization"]>=1.1 else "HIGH" if x["utilization"]>=1 else "WARNING","owner":lm[x["risk_type"]]["owner"],"escalation_contact":lm[x["risk_type"]]["escalation_contact"]})
    write_csv(output/"exposure_detail.csv",detail); write_csv(output/"daily_risk_pack.csv",daily); write_csv(output/"weekly_risk_pack.csv",weekly); write_csv(output/"escalation_log.csv",escalations); write_csv(output/"tableau_dashboard.csv",daily)
    with sqlite3.connect(db_path) as c:
        c.executescript((Path(__file__).parents[2]/"sql"/"schema.sql").read_text())
        for table,items in (("exposure_fact",detail),("escalation_log",escalations),("qa_results",checks)):
            if items:
                cols=list(items[0]); c.execute(f"DELETE FROM {table}"); c.executemany(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",[[str(x[k]) if isinstance(x[k],(date,)) else x[k] for k in cols] for x in items])
    print(f"Wrote {len(daily)} daily, {len(weekly)} weekly, {len(escalations)} escalation rows")
def main():
    p=argparse.ArgumentParser(); p.add_argument("--input",type=Path,default=Path("data/exposures.csv")); p.add_argument("--limits",type=Path,default=Path("data/limits.csv")); p.add_argument("--output",type=Path,default=Path("outputs")); p.add_argument("--db",type=Path,default=Path("outputs/risk_reporting.db")); a=p.parse_args(); run(a.input,a.limits,a.output,a.db)
if __name__=="__main__": main()
