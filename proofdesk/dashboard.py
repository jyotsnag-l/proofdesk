"""Results dashboard. Usage: streamlit run dashboard.py"""
import pandas as pd
import streamlit as st

st.title("ProofDesk results")
try:
    data = pd.read_csv("results.csv")
except (FileNotFoundError, pd.errors.EmptyDataError):
    st.info("No results yet. Run: python scripts/score.py 3")
    st.stop()

st.caption(f"{data['run'].nunique()} run(s) of each fault")
for column, (method, rows) in zip(st.columns(2), data.groupby("method")):
    column.metric(f"{method} accuracy", f"{rows['correct'].mean():.0%}",
                  f"{rows['correct'].sum()} of {len(rows)}", delta_color="off")

st.subheader("Accuracy by fault")
st.bar_chart(data.pivot_table(index="fault", columns="method", values="correct"),
             stack=False)

st.subheader("Right, wrong and unknown")
data["outcome"] = "wrong"
data.loc[data["answer"] == "unknown", "outcome"] = "said unknown (missed)"
data.loc[data["correct"] == 1, "outcome"] = "right"
st.dataframe(pd.crosstab(data["method"], data["outcome"]))

st.subheader("Real cause vs answer (confusion matrix)")
for method, rows in data.groupby("method"):
    st.write(method)
    st.dataframe(pd.crosstab(rows["expected"], rows["answer"]))

st.subheader("Average seconds per investigation")
st.dataframe(data.groupby("method")["seconds"].mean().round(1))
