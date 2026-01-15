from src.agents import SearchAgent


def example():
    agent = SearchAgent()
    results = agent.search('cat:cs.AI', max_results=2)
    print(results)

if __name__ == '__main__':
    example()
