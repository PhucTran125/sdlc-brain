from sdlc_brain.githost import Base, Commit, GitHostError, Review, check_paths
from sdlc_brain.githost.base import CONFLICT


class FakeHost:
    base_branch = "main"

    def __init__(self, existing=()):
        self.files = {p: "" for p in existing}
        self.branches = {}
        self.reviews = []
        self.state = "open"
        self.head = "head456"
        self.merges = []
        self.closed = []
        self.refuse = None
        self.cut_after_merge = False
        self.alive = True
        self.blocked = None
        self.broken = None
        self.review_broken = None
        self.unreadable = None

    def list_files(self, prefix):
        return [p for p in self.files if p.startswith(prefix)]

    def snapshot(self):
        return Base(sha="base123", paths=self.list_files("kb"))

    def propose(self, branch, base_sha, files, message):
        if self.broken:
            raise self.broken
        if branch in self.branches:
            raise GitHostError("nhánh đã tồn tại", 400)
        check_paths(files)
        self.branches[branch] = dict(files)
        return Commit(sha=self.head, base_sha=base_sha)

    def open_review(self, branch, title, description, labels):
        if self.review_broken:
            raise self.review_broken
        self.reviews.append((branch, title, description, labels))
        return Review(number=len(self.reviews), url=f"https://git.test/mr/{len(self.reviews)}")

    def review_state(self, number):
        if self.unreadable:
            raise self.unreadable
        return Review(number=number, url="https://git.test/mr/1", state=self.state)

    def close_review(self, number):
        if self.unreadable:
            raise self.unreadable
        self.closed.append(number)

    def merge_review(self, number, sha):
        self.merges.append((number, sha))
        if self.refuse:
            raise GitHostError("Git từ chối", self.refuse)
        if sha != self.head:
            raise GitHostError("sai sha", 409)
        proposed = self.branches[self.reviews[number - 1][0]]
        if any(self.files.get(path, text) != text for path, text in proposed.items()):
            self.blocked = CONFLICT
            raise GitHostError("xung đột", 405)
        self.files.update(proposed)
        if self.cut_after_merge:
            self.state = "merged"
            raise GitHostError("không kết nối được Git host: ReadTimeout")
        return "merge789"

    def token_alive(self):
        return self.alive

    def why_blocked(self, number):
        return self.blocked
