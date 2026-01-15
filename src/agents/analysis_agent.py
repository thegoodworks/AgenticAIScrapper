import pandas as pd

class AnalysisAgent:
    """Performs statistical analyses on a collection of papers."""

    def cite_count_by_year(self, papers):
        # placeholder: expects list of dicts with 'published' date
        df = pd.DataFrame(papers)
        return df['published'].apply(lambda x: x[:4]).value_counts().sort_index()
