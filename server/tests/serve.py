"""Starts the whole product with a throwaway database and stand-ins for outside services. For the end-to-end tests only."""
import pathlib, sys
here = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(here), str(here.parent)]
import httpx, uvicorn
from conftest import pg
from synaptik_server.app import create_app
from synaptik_server.config import Settings
ABSTRACT = "Potassium channels were studied in mice. We found that neurons without the channel fired more action potentials than control neurons. Results were similar in both sexes."
def fake(req):
    u = str(req.url)
    if "europepmc" in u: return httpx.Response(200, json={"hitCount": 1, "resultList": {"result": [{"id": "9", "source": "MED", "pmid": "9", "doi": "10.1234/test", "title": "A stand-in paper for testing.", "authorString": "Tester A.", "pubYear": "2024", "abstractText": ABSTRACT}]}})
    if "crossref" in u: return httpx.Response(200, json={"message": {"title": ["A stand-in paper for testing"]}})
    return httpx.Response(200, json={"content": [{"type": "text", "text": '[{"id":"pmid:9","says":"Neurons without the channel fired more.","stance":"supports","quote":"neurons without the channel fired more action potentials than control neurons","system":"Rat or mouse","level":"Cell"},{"id":"pmid:9","says":"Invented.","stance":"supports","quote":"these exact words are nowhere in the abstract at all","system":"Human","level":"Cell"}]'}], "usage": {"input_tokens": 1, "output_tokens": 1}})
g = getattr(pg, "__wrapped__", None) or pg.__pytest_wrapped__.obj; it = g(); url = next(it)
try: uvicorn.run(create_app(Settings(database_url=url, secure_cookies=False, static_dir=str(here.parent.parent / "dist"), ai_key="stand-in", ai_model="stand-in"), httpx.Client(transport=httpx.MockTransport(fake))), host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
finally: next(it, None)
