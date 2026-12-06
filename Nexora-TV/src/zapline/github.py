"""Issue / discussion parsing and a minimal GitHub REST + GraphQL client (stdlib only)."""
from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass, field

from .constants import OWNER, REPO
from .models import IssueData

ISSUE_FIELDS = {
    "Stream ID": "stream_id",
    "Channel ID": "channel_id",
    "Feed ID": "feed_id",
    "Stream URL": "stream_url",
    "Live 24/7": "live_247",
    "Geo-blocked": "geo_blocked",
    "Quality": "quality",
    "HTTP User-Agent": "http_user_agent",
    "HTTP User Agent": "http_user_agent",
    "HTTP Referrer": "http_referrer",
    "What happened to the stream?": "reason",
    "Reason": "reason",
    "Notes": "notes",
}


def parse_issue_body(body: str | None, fields: dict[str, str] | None = None, map_yes_no: bool = True) -> IssueData:
    """Turn a GitHub issue-form body (``### Label`` sections) into an :class:`IssueData`."""
    fields = fields or ISSUE_FIELDS
    values: dict[str, str] = {}
    for chunk in (body or "").split("###"):
        parts = [p for p in re.split(r"\r?\n", chunk) if p]
        if not parts:
            continue
        label = re.sub(r" \(optional\)| \(required\)", "", parts[0], count=1).strip()
        value = "\r\n".join(parts[1:]).strip()
        if not label or not value:
            continue
        key = fields.get(label)
        if not key:
            continue
        if value in ("_No response_", "None"):
            value = ""
        elif map_yes_no and value == "Yes":
            value = "TRUE"
        elif map_yes_no and value == "No":
            value = "FALSE"
        values[key] = value
    return IssueData(values)


@dataclass
class Issue:
    number: int
    labels: list[str]
    data: IssueData = field(default_factory=IssueData)


@dataclass
class Discussion:
    number: int
    category: str
    data: IssueData = field(default_factory=IssueData)


def _request(url: str, payload: dict | None = None) -> object:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "zapline"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def load_issues(labels: str | list[str] | None = None) -> list[Issue]:
    label_str = ",".join(labels) if isinstance(labels, list) else (labels or "")
    issues: list[Issue] = []
    page = 1
    while True:
        url = (f"https://api.github.com/repos/{OWNER}/{REPO}/issues?per_page=100&page={page}"
               f"&state=open&direction=asc&labels={label_str}")
        rows = _request(url)
        if not rows:
            break
        for row in rows:  # type: ignore[union-attr]
            if "pull_request" in row:
                continue
            issues.append(Issue(row["number"], [l["name"] for l in row.get("labels", [])],
                                parse_issue_body(row.get("body"))))
        page += 1
    return issues


def load_discussions() -> list[Discussion]:
    query = """
    query ($owner: String!, $repo: String!, $cursor: String) {
      repository(owner: $owner, name: $repo) {
        discussions(first: 100, after: $cursor, states: OPEN,
                    orderBy: {field: CREATED_AT, direction: ASC}) {
          nodes { number body category { name } }
          pageInfo { endCursor hasNextPage }
        }
      }
    }"""
    out: list[Discussion] = []
    cursor = None
    while True:
        result = _request("https://api.github.com/graphql",
                          {"query": query, "variables": {"owner": OWNER, "repo": REPO, "cursor": cursor}})
        block = result["data"]["repository"]["discussions"]  # type: ignore[index]
        for node in block["nodes"]:
            out.append(Discussion(node["number"], node["category"]["name"],
                                  parse_issue_body(node["body"], {"Stream ID": "stream_id"}, map_yes_no=False)))
        if not block["pageInfo"]["hasNextPage"]:
            return out
        cursor = block["pageInfo"]["endCursor"]
