from sdlc_brain.githost import Commit, GitHostError, Review, check_paths


class FakeHost:
    base_branch = "main"

    def __init__(self, existing=()):
        self.files = {p: "" for p in existing}
        self.branches = {}
        self.reviews = []
        self.state = "open"
        self.head = "head456"
        self.merges = []
        self.refuse = None
        self.cut_after_merge = False
        self.alive = True
        self.blocked = None
        self.broken = None

    def list_files(self, prefix):
        return [p for p in self.files if p.startswith(prefix)]

    def create_branch(self, name):
        if name in self.branches:
            raise GitHostError("nhánh đã tồn tại", 400)
        self.branches[name] = {}
        return "base123"

    def commit_files(self, branch, files, message):
        if self.broken:
            raise GitHostError(self.broken, 500)
        check_paths(files)
        self.branches[branch] = dict(files)
        return Commit(sha=self.head, base_sha="base123")

    def open_review(self, branch, title, description, labels):
        self.reviews.append((branch, title, description, labels))
        return Review(number=len(self.reviews), url=f"https://git.test/mr/{len(self.reviews)}")

    def review_state(self, number):
        return Review(number=number, url="https://git.test/mr/1", state=self.state)

    def merge_review(self, number, sha):
        self.merges.append((number, sha))
        if self.refuse:
            raise GitHostError("Git từ chối", self.refuse)
        if sha != self.head:
            raise GitHostError("sai sha", 409)
        self.state = "merged"
        if self.cut_after_merge:
            raise GitHostError("không kết nối được Git host: ReadTimeout")
        return "merge789"

    def token_alive(self):
        return self.alive

    def why_blocked(self, number):
        return self.blocked
