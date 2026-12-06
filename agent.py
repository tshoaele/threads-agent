import os, json, time, difflib, datetime, requests
BUFFER = "https://api.buffer.com"
HEAD = {"Authorization": "Bearer " + os.environ["BUFFER_API_KEY"], "Content-Type": "application/json"}
ORG = "6850395ed00e6701e40dbca1"
CHANNELS = ["6a1c7e40c687a22dd4476a2c", "6abbf7afea19ca0bde25d1af"]
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
DRY = os.environ.get("DRY_RUN") == "1"
NL = chr(10)
WEEKDAY = [(5,30),(7,30),(10,0),(12,30),(14,30),(15,45),(16,45),(17,45),(18,45),(19,45)]
WEEKEND = [(7,0),(9,0),(11,0),(13,30),(15,0),(16,15),(17,30),(18,30),(19,15),(20,0)]
HQ = 'query { posts(first: 100, input: {organizationId: "%s", sort: [{field: dueAt, direction: desc}], filter: {status: [sent, scheduled]}}) { edges { node { text } } } }' % ORG
def buffer(query): r = requests.post(BUFFER, headers=HEAD, json={"query": query}, timeout=60); r.raise_for_status(); return r.json()
def history(): data = buffer(HQ); assert "errors" not in data, "History query failed: " + json.dumps(data); return [e["node"]["text"] for e in data["data"]["posts"]["edges"]]
def ask(prompt): url = "https://generativelanguage.googleapis.com/v1beta/models/" + MODEL + ":generateContent"; body = {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]}; r = requests.post(url, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, json=body, timeout=120); r.raise_for_status(); parts = r.json()["candidates"][0]["content"]["parts"]; return "".join(p.get("text", "") for p in parts)
def write_posts(past, local): prompt = open("style.md").read() + NL + NL + "Today is " + local.strftime("%A %d %B %Y") + ". Search the web for anime and AI news from the last 24 hours and react to one real item in one post." + NL + NL + "Recent posts, never repeat or echo these:" + NL + NL.join(past[:60]) + NL + NL + "Return ONLY a JSON array of exactly 10 strings, the 10 posts, with no other text."; out = ask(prompt); return json.loads(out[out.index("["):out.rindex("]") + 1])
def is_repeat(p, past): return any(difflib.SequenceMatcher(None, p.lower(), h.lower()).ratio() > 0.75 for h in past)
def schedule(text, ch, due): q = 'mutation { createPost(input: {text: %s, channelId: "%s", schedulingType: automatic, mode: customScheduled, dueAt: "%s"}) { ... on PostActionSuccess { post { id } } ... on MutationError { message } } }' % (json.dumps(text, ensure_ascii=False), ch, due); print(buffer(q)); time.sleep(1)
def prep(): past = history(); now = datetime.datetime.now(datetime.timezone.utc); local = now + datetime.timedelta(hours=2); posts = write_posts(past, local); clean = [p for p in posts if not is_repeat(p, past)]; print("Dropped as repeats:", len(posts) - len(clean)); return clean, (WEEKEND if local.weekday() >= 5 else WEEKDAY), now.strftime("%Y-%m-%d")
clean, slots, day = prep()
for text, (h, m) in zip(clean, slots): due = "%sT%02d:%02d:00.000Z" % (day, h, m); print(due, text); DRY or [schedule(text, ch, due) for ch in CHANNELS]
