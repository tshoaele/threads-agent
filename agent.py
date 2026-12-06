import os, json, re, time, difflib, datetime, requests

BUFFER = "https://api.buffer.com"
HEAD = {"Authorization": "Bearer " + os.environ["BUFFER_API_KEY"], "Content-Type": "application/json"}
ORG = "6850395ed00e6701e40dbca1"
CHANNELS = ["6a1c7e40c687a22dd4476a2c", "6abbf7afea19ca0bde25d1af"]
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
DRY = os.environ.get("DRY_RUN") == "1"

WEEKDAY = [(5,30),(7,30),(10,0),(12,30),(14,30),(15,45),(16,45),(17,45),(18,45),(19,45)]
WEEKEND = [(7,0),(9,0),(11,0),(13,30),(15,0),(16,15),(17,30),(18,30),(19,15),(20,0)]

def buffer(query):
r = requests.post(BUFFER, headers=HEAD, json={"query": query}, timeout=60)
r.raise_for_status()
return r.json()

def history():
q = 'query { posts(first: 100, input: {organizationId: "%s", sort: [{field: dueAt, direction: desc}], filter: {status: [sent, scheduled]}}) { edges { node { text } } } }' % ORG
data = buffer(q)
if "errors" in data:
raise SystemExit("History query failed: " + json.dumps(data["errors"]))
return [e["node"]["text"] for e in data["data"]["posts"]["edges"]]

def write_posts(past):
now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)
weekend = now.weekday() >= 5
prompt = open("style.md").read()
prompt += "\n\nToday is " + now.strftime("%A %d %B %Y") + ". Search the web for anime and AI news from the last 24 hours and react to one real item in one post."
prompt += "\n\nRecent posts, never repeat or echo these:\n" + "\n".join(past[:60])
prompt += "\n\nReturn ONLY a JSON array of exactly 10 strings, the 10 posts, with no other text."
url = "https://generativelanguage.googleapis.com/v1beta/models/" + MODEL + ":generateContent"
body = {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]}
r = requests.post(url, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, json=body, timeout=120)
r.raise_for_status()
out = r.json()["candidates"][0]["content"]["parts"][0]["text"]
posts = json.loads(re.search(r"[.*]", out, re.S).group(0))
return posts, weekend

def main():
past = history()
posts, weekend = write_posts(past)
clean = []
for p in posts:
if any(difflib.SequenceMatcher(None, p.lower(), h.lower()).ratio() > 0.75 for h in past):
print("Skipped as a repeat:", p)
else:
clean.append(p)
slots = WEEKEND if weekend else WEEKDAY
day = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
for text, (h, m) in zip(clean, slots):
due = "%sT%02d:%02d:00.000Z" % (day, h, m)
print(due, text)
if DRY:
continue
for ch in CHANNELS:
q = 'mutation { createPost(input: {text: %s, channelId: "%s", schedulingType: automatic, mode: customScheduled, dueAt: "%s"}) { ... on PostActionSuccess { post { id } } ... on MutationError { message } } }' % (json.dumps(text, ensure_ascii=False), ch, due)
print(buffer(q))
time.sleep(1)

main()
