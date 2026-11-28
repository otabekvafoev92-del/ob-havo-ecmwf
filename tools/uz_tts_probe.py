"""Probe: Uzbek speech with UAzimov/Uzbek-tts-chatterbox (MIT, a LoRA on ResembleAI chatterbox) on CPU → out/uz_probe.wav"""
import os, re, sys, time
sys.path.insert(0, os.environ.get('CFT', 'chatterbox-finetuning'))
os.chdir(os.environ.get('CFT', 'chatterbox-finetuning'))
import torch, torchaudio
from safetensors.torch import load_file
from src.config import TrainConfig
from src.chatterbox_.tts import ChatterboxTTS
from src.model import resize_and_load_t3_weights
from src.chatterbox_.models.t3.t3 import T3
from peft import LoraConfig, get_peft_model

cfg = TrainConfig()
eng = ChatterboxTTS.from_local(cfg.model_dir, device="cpu")
hp = eng.t3.hp; hp.text_tokens_dict_size = cfg.new_vocab_size
new_t3 = resize_and_load_t3_weights(T3(hp=hp), eng.t3.state_dict())
peft_cfg = LoraConfig(r=128, lora_alpha=256, target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj", "spkr_enc"],
                      lora_dropout=0.05, bias="none", modules_to_save=["text_emb", "text_head"])
model = get_peft_model(new_t3, peft_cfg)
sd = load_file(os.environ['ADAPTER'])
missing, unexpected = model.load_state_dict(sd, strict=False)
print('missing', len(missing), 'unexpected', len(unexpected), flush=True)
eng.t3 = model.merge_and_unload() if hasattr(model, 'merge_and_unload') else model
eng.t3.eval()
txt = "Qishda shahar ustida havo ko'pincha jim turadi. Tutun, chang va mashina gazlari tepaga ko'tarilmaydi."
t0 = time.time()
wav = eng.generate(txt)
print('generated', wav.shape, round(time.time() - t0, 1), 's', flush=True)
out = os.environ.get('OUT', '/tmp/uz_probe.wav'); torchaudio.save(out, wav.cpu(), eng.sr); print('saved', out, eng.sr)
