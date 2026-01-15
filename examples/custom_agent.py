from src.agents import SearchAgent

class CustomAgent(SearchAgent):
    def run_custom(self):
        return self.search('cat:cs.AI', max_results=1)

if __name__ == '__main__':
    a = CustomAgent()
    print(a.run_custom())
