"""Uzbek speech: UAzimov/Uzbek-tts-chatterbox (MIT; a LoRA on ResembleAI chatterbox, the standard multilingual model), on CPU.
Needs the toolkit github.com/gokhaneraslan/chatterbox-finetuning set up with is_turbo=False (CFT = its folder) and the adapter (UZ_ADAPTER).
speak(text) → numpy float32 mono at 24 kHz. Numbers are spelled out in Uzbek words first (the model does not read digits)."""
import os, re, sys
import numpy as np

UNITS = ['nol', 'bir', 'ikki', 'uch', "to'rt", 'besh', 'olti', 'yetti', 'sakkiz', "to'qqiz"]
TENS = ['', "o'n", 'yigirma', "o'ttiz", 'qirq', 'ellik', 'oltmish', 'yetmish', 'sakson', "to'qson"]


def words(n):
    n = int(n)
    if n < 10: return UNITS[n]
    if n < 100: return TENS[n // 10] + ('' if n % 10 == 0 else ' ' + UNITS[n % 10])
    if n < 1000: return ('' if n // 100 == 1 else UNITS[n // 100] + ' ') + 'yuz' + ('' if n % 100 == 0 else ' ' + words(n % 100))
    if n < 1000000: return ('' if n // 1000 == 1 else words(n // 1000) + ' ') + 'ming' + ('' if n % 1000 == 0 else ' ' + words(n % 1000))
    return str(n)


def ordinal(n):
    w = words(n); return w + ('nchi' if w[-1] in 'aeiou' else 'inchi')


def normalize(t):
    t = re.sub('[ʻʼ‘’`]', "'", t)
    t = t.replace('«', '').replace('»', '').replace('—', ',').replace('…', '.').replace('El Niño', 'El Ninyo')
    for a, b in (('ECMWF', 'Yevropa prognoz markazi'), ('MET Norway', 'Norvegiya meteoxizmati'), ('Open-Meteo', 'Open Meteo'), ('NOAA', 'Amerika meteoxizmati'),
                 ('Copernicus', 'Kopernikus'), ("(tog')", "tog'lari"), ('El Ninyo', 'El Ninyo')):
        t = t.replace(a, b)
    t = re.sub(r'(\d+)-yil', lambda m: ordinal(m.group(1)) + ' yil', t)
    MON = 'yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|oktabr|noyabr|dekabr'
    t = re.sub(rf'(\d+)-?\s*({MON})', lambda m: ordinal(m.group(1)) + ' ' + m.group(2), t)  # "3 dekabr" → "uchinchi dekabr"
    t = re.sub(r'(\d+),5', lambda m: words(m.group(1)) + ' yarim', t)                        # "1,5 km" → "bir yarim km"
    t = re.sub(r'(\d+),(\d)', lambda m: words(m.group(1)) + ' butun ' + words(m.group(2)), t)
    t = re.sub(r'(\d+)\s?%\s?(dan|ga|da)\b', lambda m: words(m.group(1)) + ' foiz' + m.group(2), t)
    # signed degrees as Uzbek forecasters say them: "−5°" → "besh daraja sovuq", "+5°" → "besh daraja iliq" (no "minus"/"plyus", which the voice reads with an accent)
    SUF = {'ga': 'qa', 'gacha': 'qacha', 'dan': 'dan', None: ''}
    t = re.sub(r'(?<![\d\w])([+−-])\s?(\d+)°(?:\s?(ga|gacha|dan)\b)?', lambda m: words(m.group(2)) + ' daraja ' + ('iliq' if m.group(1) == '+' else 'sovuq') + SUF[m.group(3)], t)
    t = re.sub(r'(\d+)°(?:\s?(ga|gacha|dan)\b)?', lambda m: words(m.group(1)) + ' daraja' + (m.group(2) or ''), t)
    t = re.sub(r'(\d+)\s?km', lambda m: words(m.group(1)) + ' kilometr', t)
    t = re.sub(r'(yarim)\s?km', r'\1 kilometr', t)
    t = re.sub(r'(\d+)\s?%', lambda m: words(m.group(1)) + ' foiz', t)
    t = re.sub(r'(\d+)', lambda m: words(m.group(1)), t)
    return re.sub(r'\s+', ' ', t).strip()


_ENG = None


def _engine():
    global _ENG
    if _ENG is not None: return _ENG
    cft = os.environ['CFT']; sys.path.insert(0, cft); here = os.getcwd(); os.chdir(cft)
    try:
        import torch
        from safetensors.torch import load_file
        from src.config import TrainConfig
        from src.chatterbox_.tts import ChatterboxTTS
        from src.model import resize_and_load_t3_weights
        from src.chatterbox_.models.t3.t3 import T3
        from peft import LoraConfig, get_peft_model
        cfg = TrainConfig(); eng = ChatterboxTTS.from_local(cfg.model_dir, device='cpu')
        hp = eng.t3.hp; hp.text_tokens_dict_size = cfg.new_vocab_size
        t3 = resize_and_load_t3_weights(T3(hp=hp), eng.t3.state_dict())
        m = get_peft_model(t3, LoraConfig(r=128, lora_alpha=256, target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj', 'spkr_enc'],
                                          lora_dropout=0.05, bias='none', modules_to_save=['text_emb', 'text_head']))
        miss, _ = m.load_state_dict(load_file(os.environ['UZ_ADAPTER']), strict=False)
        print('uz tts: missing keys', len([k for k in miss if 'lora' in k or 'modules_to_save' in k]), flush=True)
        eng.t3 = m.merge_and_unload(); eng.t3.eval(); torch.manual_seed(7)
        _ENG = eng
    finally:
        os.chdir(here)
    return _ENG


def speak(text):
    import torch
    eng = _engine()
    with torch.inference_mode():
        wav = eng.generate(normalize(text))
    a = wav.squeeze(0).cpu().numpy().astype(np.float32)
    return a[int(0.2 * eng.sr):], eng.sr  # the first 200 ms can carry a click (the model card's advice)


if __name__ == '__main__':
    print(normalize(' '.join(sys.argv[1:]) or "Toshkentda +4° bo‘lsa, 2 km balandlikda −6° atrofida. 2026-yilda 83% ehtimol."))
