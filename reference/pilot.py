"""Synthetic illustration only. Run with Python 3 and scikit-learn."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn import __version__
job="Build Python APIs for semantic search. Evaluate retrieval with recall. Store results in SQL."
rows=[
("Built Python APIs for semantic search. Measured retrieval recall and stored results in SQL.","Used Python to build endpoints for meaning-based lookup. Measured the fraction of relevant items returned and saved the measurements using SQL."),
("Built Python APIs for a calendar. Saved events in SQL.","Built a calendar with endpoints in Python. Used SQL to persist events."),
("Implemented semantic search in Java. Evaluated retrieval with recall.","Built meaning-based lookup in Java. Measured the share of relevant items returned."),
("Created Python scripts for SQL reporting.","Wrote reports with SQL and Python scripts."),
("Built an image classifier in Java.","Implemented a Java image classification model."),
("Built Python APIs for semantic search. Used SQL for storage.","Created meaning-based lookup endpoints in Python. Stored data using SQL."),
("Tested retrieval recall on a search benchmark in Python.","Used Python to measure the fraction of relevant results returned on a lookup benchmark."),
("Designed a dashboard in React.","Created a React dashboard design.")]
v=TfidfVectorizer().fit([job]+[s for pair in rows for s in pair])
def rank(docs):
    scores=cosine_similarity(v.transform([job]),v.transform(docs))[0]
    return sorted(range(len(rows)),key=lambda i:(-scores[i],i)),scores
print("sklearn",__version__)
base=[a for a,b in rows]
order,orig=rank(base)
for i,(_,b) in enumerate(rows):
    other,s=rank(base[:i]+[b]+base[i+1:])
    print(f'P{i+1} {orig[i]:.3f} -> {s[i]:.3f} rank {order.index(i)+1} -> {other.index(i)+1} flip {(i in order[:3]) != (i in other[:3])}')
