"""Natural Uzbek speech: Aisha's Navoiy TTS (Apache-2.0, a CosyVoice2-0.5B LLM checkpoint) on the CosyVoice2 runtime, on CPU.
Env: COSYVOICE (the CosyVoice checkout), NAVOIY (the navoiy-tts folder: checkpoint, uztts, demo), NAVOIY_BASE (CosyVoice2-0.5B),
     NAVOIY_REF (the reference voice wav; default the model's own demo voice demo/calm_intro.wav).
speak(text) → (numpy float32 mono, 24000). The model is loaded once."""
import json, os, random, sys
from pathlib import Path
import numpy as np

_M = None


def _model():
    global _M
    if _M is not None: return _M
    cv, nv = Path(os.environ['COSYVOICE']).resolve(), Path(os.environ['NAVOIY']).resolve()
    sys.path.insert(0, str(cv)); sys.path.insert(0, str(cv / 'third_party' / 'Matcha-TTS')); sys.path.insert(0, str(nv))
    import torch
    from cosyvoice.cli.cosyvoice import CosyVoice2
    from uztts.normalize import normalize
    random.seed(1986); torch.manual_seed(1986)
    m = CosyVoice2(str(Path(os.environ['NAVOIY_BASE']).resolve()), load_jit=False, load_trt=False, fp16=False)
    st = torch.load(nv / 'emotion_600h_joint.pt', map_location='cpu', weights_only=True)
    for k in ('state_dict', 'model', 'llm'):
        if isinstance(st, dict) and isinstance(st.get(k), dict): st = st[k]
    m.model.llm.load_state_dict(st, strict=False); m.model.llm.eval()
    emo = {e['uz'].lower(): e for e in json.loads((nv / 'emotions_40h.json').read_text(encoding='utf-8'))}
    calm = next((e for k, e in emo.items() if 'calm' in e['tag'].lower()), next(iter(emo.values())))
    ref = os.environ.get('NAVOIY_REF') or str(nv / 'demo' / 'calm_intro.wav')
    _M = (m, normalize, calm['instruct'].strip() + '<|endofprompt|>', ref)
    return _M


def speak(text):
    import torch
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import uz_tts  # numbers, degrees, km and % in Uzbek words
    m, normalize, instr, ref = _model()
    t = uz_tts.normalize(text)
    # the model learned standard Uzbek Latin: oʻ gʻ with U+02BB and the stop with U+02BC, not a plain apostrophe
    t = t.replace("o'", 'oʻ').replace("g'", 'gʻ').replace("O'", 'Oʻ').replace("G'", 'Gʻ').replace("'", 'ʼ')
    t = normalize(t, mode='infer')
    out = []
    with torch.inference_mode():
        for r in m.inference_instruct2(t, instr, ref, stream=False, speed=1.0):
            out.append(r['tts_speech'].detach().cpu())
    a = torch.cat(out, dim=1).squeeze(0).numpy().astype(np.float32)
    return a, 24000
