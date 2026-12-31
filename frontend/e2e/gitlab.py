"""GitLab giả cho e2e: đủ các API mà ứng dụng gọi, giữ mọi thứ trong bộ nhớ."""

from __future__ import annotations

import hashlib
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

BRANCHES: dict[str, dict] = {"main": {"sha": "base000", "files": {}}}
REQUESTS: list[dict] = []


class GitLab(BaseHTTPRequestHandler):
    def log_message(self, *_: object) -> None:
        return

    def reply(self, status: int, body: object) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_call(self) -> None:
        size = int(self.headers.get("content-length") or 0)
        body = json.loads(self.rfile.read(size) or b"{}")
        token = self.headers.get("private-token", "")
        if not token.startswith("glpat-e2e-"):
            return self.reply(401, {"message": "401 Unauthorized"})
        user = token.removeprefix("glpat-e2e-")
        path = unquote(self.path).partition("?")[0]
        if path == "/api/v4/user":
            return self.reply(200, {"username": user})
        if path.endswith("/personal_access_tokens/self"):
            return self.reply(200, {"scopes": ["api"], "expires_at": "2099-12-31"})
        if path.endswith("/repository/tree"):
            files = [{"path": p, "type": "blob"} for p in BRANCHES["main"]["files"]]
            return self.reply(200, files) if files else self.reply(404, {"message": "404 Tree"})
        if "/repository/branches/" in path:
            sha = BRANCHES[path.rsplit("/branches/", 1)[1]]["sha"]
            return self.reply(200, {"commit": {"id": sha}})
        if path.endswith("/repository/commits"):
            return self.commit(body)
        if self.command == "POST" and path.endswith("/merge_requests"):
            iid = len(REQUESTS) + 1
            url = f"http://127.0.0.1:8099/mr/{iid}"
            REQUESTS.append(
                {"iid": iid, "web_url": url, "state": "opened", "by": user, **body}
            )
            return self.reply(201, REQUESTS[-1])
        found = re.search(r"/merge_requests/(\d+)(/merge)?$", path)
        if found is None:
            return self.reply(404, {"message": "404 Not Found"})
        request = REQUESTS[int(found[1]) - 1]
        if body.get("state_event") == "close":
            request["state"] = "closed"
        if found[2]:
            source = BRANCHES[request["source_branch"]]
            if body.get("sha") != source["sha"]:
                return self.reply(409, {"message": "SHA does not match HEAD of source branch"})
            BRANCHES["main"]["files"] |= source["files"]
            BRANCHES["main"]["sha"] = f"merge{found[1]}"
            request |= {"state": "merged", "merged_by": user, "merge_commit_sha": "m" * 40}
        return self.reply(200, request)

    def commit(self, body: dict) -> None:
        added = {a["file_path"]: a["content"] for a in body["actions"]}
        if body["branch"] in BRANCHES or set(added) & set(BRANCHES["main"]["files"]):
            return self.reply(400, {"message": "A file with this name already exists"})
        sha = hashlib.sha1(json.dumps(body).encode()).hexdigest()  # noqa: S324
        BRANCHES[body["branch"]] = {"sha": sha, "files": added}
        return self.reply(201, {"id": sha, "parent_ids": [body["start_sha"]]})

    do_GET = do_POST = do_PUT = handle_call


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8099), GitLab).serve_forever()
