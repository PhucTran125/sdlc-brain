from sdlc_brain.githost import Commit, GitHostError, Review, check_paths


class FakeHost:
    base_branch = "main"

    def __init__(self, existing=()):
        self.files = {p: "" for p in existing}
        self.branches = {}
        self.reviews = []
        self.state = "open"

    def list_files(self, prefix):
        return [p for p in self.files if p.startswith(prefix)]

    def create_branch(self, name):
        if name in self.branches:
            raise GitHostError("nhánh đã tồn tại")
        self.branches[name] = {}
        return "base123"

    def commit_files(self, branch, files, message):
        check_paths(files)
        self.branches[branch] = dict(files)
        return Commit(sha="head456", base_sha="base123")

    def open_review(self, branch, title, description, labels):
        self.reviews.append((branch, title, description, labels))
        return Review(number=len(self.reviews), url=f"https://git.test/mr/{len(self.reviews)}")

    def review_state(self, number):
        return Review(number=number, url="https://git.test/mr/1", state=self.state)
