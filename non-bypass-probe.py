"""Runs only in the disposable canary's manually dispatched GitHub workflow."""
import datetime
import json
import os
import time
import urllib.error
import urllib.request

repo = os.environ["GITHUB_REPOSITORY"]
assert repo == "shin1ohno/setup-guard-canary-20261203-022a2c69"
token = os.environ["GH_TOKEN"]
green = int(os.environ["GREEN_PR"])
red = int(os.environ["RED_PR"])

def api(path, method="GET", body=None):
    payload = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request("https://api.github.com/repos/" + repo + "/" + path,
        data=payload, method=method, headers={"Authorization":"Bearer " + token,
            "Accept":"application/vnd.github+json", "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)

def merge_probe(number, expected):
    for attempt in range(30):
        status, pr = api("pulls/" + str(number))
        assert status == 200 and pr["state"] == "open"
        if pr["mergeable"] is not None:
            break
        time.sleep(2)
    assert pr["mergeable"] is True, pr["mergeable_state"]
    status, before = api("git/ref/heads/main")
    assert status == 200
    payload = {"merge_method":"squash", "sha":pr["head"]["sha"]}
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    status, response = api("pulls/" + str(number) + "/merge", "PUT", payload)
    ended = datetime.datetime.now(datetime.timezone.utc).isoformat()
    ref_status, after = api("git/ref/heads/main")
    assert ref_status == 200
    record = dict(pr=number, expected=expected, status=status, response=response,
        main_before=before["object"]["sha"], main_after=after["object"]["sha"],
        started=started, ended=ended, command="PUT repos/" + repo + "/pulls/" + str(number) + "/merge",
        body=payload, actor="GitHub Actions repository installation GITHUB_TOKEN; not repository admin")
    print("PROBE_RESULT " + json.dumps(record), flush=True)
    if expected == "accepted":
        assert status == 200 and response["merged"] and record["main_before"] != record["main_after"]
    else:
        assert status in (403, 405, 409) and record["main_before"] == record["main_after"]
        message = response.get("message", "").lower()
        assert any(word in message for word in ("required status", "required check", "protected branch", "base branch policy")), message

merge_probe(green, "accepted")
merge_probe(red, "rejected")
