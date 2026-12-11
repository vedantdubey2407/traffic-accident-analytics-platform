import plotly.express as px
import streamlit as st

from common import q, setup_page

setup_page("Data quality")

res = q("""SELECT rule_id, dataset, rule_name, description, total_records, passed, failed, pass_rate::float AS pass_rate, run_id
           FROM dq.rule_results
           WHERE run_id = (SELECT run_id FROM dq.rule_results ORDER BY run_ts DESC LIMIT 1)
           ORDER BY rule_id""")
if res.empty:
    st.warning("No data-quality results yet. Run the pipeline first.")
    st.stop()

overall = res["passed"].sum() / res["total_records"].sum()
c1, c2, c3 = st.columns(3)
c1.metric("Rules", len(res))
c2.metric("Overall pass rate", f"{overall * 100:.4f}%")
c3.metric("Failed checks", f"{int(res['failed'].sum()):,}")
st.caption(f"Overall pass rate = sum(passed) / sum(checks) over all rules = "
           f"{int(res['passed'].sum()):,} / {int(res['total_records'].sum()):,}. Run `{res['run_id'].iloc[0]}`.")

fig = px.bar(res, x="rule_id", y="failed", color="dataset", hover_data=["rule_name", "pass_rate"],
             title="Failed records per rule")
st.plotly_chart(fig, width="stretch")
show = res.drop(columns=["run_id"]).copy()
show["pass_rate"] = (show["pass_rate"] * 100).round(4).astype(str) + "%"
st.dataframe(show, width="stretch", hide_index=True)

st.subheader("Rejected records (sample)")
rej = q("""SELECT dataset, rule_id, rule_name, record_key, reason FROM dq.rejected_records
           ORDER BY dataset, rule_id LIMIT 500""")
st.dataframe(rej, width="stretch", hide_index=True)
