# model/leaderboard_manager.py
from collections import defaultdict

class LeaderboardManager:
    def __init__(self):
        self.scores = defaultdict(int)
        self.entries = []

    def update_score(self, user: str, score: int):
        if user not in self.scores or score > self.scores[user]:
            self.scores[user] = score
        self.entries.append((user, score))

    def get_top_n(self, n=10):
        sorted_scores = sorted(self.scores.items(), key=lambda x: x[1], reverse=True)
        return sorted_scores[:n]

    def get_all_entries(self):
        return self.entries
