from pathlib import Path
import os, json
import numpy as np
from tokenizers import Tokenizer
import onnxruntime as ort
ort.disable_telemetry_events()

MODELS = ("all-MiniLM-L6-v2","paraphrase-MiniLM-L3-v2")
ROOT = Path(__file__).resolve().parent

class Encoder:
    """Mean-pool and normalize Sentence Transformers ONNX outputs."""
    def __init__(self, name: str):
        if name not in MODELS:
            raise ValueError(name)
        def locate(file: str) -> str:
            if os.getenv("MODEL_ROOT"):
                return str(Path(os.environ["MODEL_ROOT"])/name/Path(file).name)
            from huggingface_hub import hf_hub_download
            return hf_hub_download("sentence-transformers/"+name,file)
        self.tok = Tokenizer.from_file(locate("tokenizer.json"))
        self.tok.enable_truncation(max_length=128)
        opt=ort.SessionOptions()
        opt.intra_op_num_threads=2
        self.net=ort.InferenceSession(locate("onnx/model_quint8_avx2.onnx"),opt,providers=["CPUExecutionProvider"])

    def encode(self, text: str) -> list[float]:
        t=self.tok.encode(text.replace("_"," ").lower())
        inputs=dict(input_ids=[t.ids],attention_mask=[t.attention_mask],token_type_ids=[t.type_ids])
        v=self.net.run(None,{x.name:np.asarray(inputs[x.name],dtype=np.int64) for x in self.net.get_inputs()})[0][0].mean(axis=0)
        return (v/np.linalg.norm(v)).tolist()

if __name__=="__main__":
    docs={k:k+" "+r for k,a,r in (chunk.split(" | ") for chunk in (ROOT/"policies.txt").read_text().strip().split("\n\n"))}
    probes=json.loads((ROOT/"queries.json").read_text())
    report={}
    for model in MODELS:
        encoder=Encoder(model)
        vectors=np.array([encoder.encode(v) for v in docs.values()])
        results=[]
        for key,questions in probes.items():
            for q in questions:
                pred=list(docs)[int(np.argmax(vectors @ encoder.encode(q)))]
                results.append(dict(query=q,expected=key,predicted=pred))
        report[model]=dict(correct=sum(r["expected"]==r["predicted"] for r in results),total=len(results),rows=results)
        print(model,report[model]["correct"],len(results))
    (ROOT/"retrieval-report.json").write_text(json.dumps(report,indent=2))
