import json, time, sys
from pathlib import Path
import ollama
ROOT = Path("/Users/fangsiyu/Desktop/market_final")
schema = json.loads((ROOT / "schema_for_llm/extraction_schema.json").read_text())
prompt = (ROOT / "schema_for_llm/extraction_prompt.md").read_text()
sid = sys.argv[1]
think = sys.argv[2] if len(sys.argv) > 2 else "false"
think = False if think == "false" else think
text = (ROOT / f"DATA/prep/text/{sid}.txt").read_text()
t0 = time.time()
r = ollama.chat(model="qwen3.8:27b", messages=[{"role": "user", "content": prompt.replace("{report_text}", text)}],
                format=schema, think=think, options={"temperature": 0, "num_ctx": 32768})
print("chars", len(text), "wall", round(time.time() - t0, 1))
print("prompt_tokens", r.prompt_eval_count, "prompt_s", round(r.prompt_eval_duration / 1e9, 1),
      "out_tokens", r.eval_count, "out_s", round(r.eval_duration / 1e9, 1), "load_s", round(r.load_duration / 1e9, 1))
print("thinking_chars", len(r.message.thinking or ""))
out = json.loads(r.message.content)
print(json.dumps(out, ensure_ascii=False, indent=1)[:2500])
