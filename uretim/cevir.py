"""Türkçe görsel fikrini yerel ve ücretsiz olarak İngilizceye çevirir.

FLUX.2 klein ile zaten inen Qwen3-4B metin kodlayıcısını (Apache-2.0, tam Qwen3ForCausalLM) sohbet modeli olarak kullanır;
yeni indirme yok, anahtar yok, internet yok.

Kullanım: python uretim/cevir.py --metin "<türkçe>"
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uretim.ortak import sonuc_yaz  # noqa: E402

MODEL = "black-forest-labs/FLUX.2-klein-4B"
SISTEM = (
    "You translate Turkish image and video ideas into natural English for an image generator. "
    "Translate faithfully: keep every subject, place, color, action and detail; add nothing, explain nothing. "
    "Output only the English translation."
)


def _yerel_yol():
    """Önbellekteki FLUX.2 klein anlık görüntüsü (tam snapshot eksik dosya yüzünden reddedildiği için klasörü doğrudan bul)."""
    from huggingface_hub import constants
    kok = os.path.join(constants.HF_HUB_CACHE, "models--" + MODEL.replace("/", "--"), "snapshots")
    for ad in sorted(os.listdir(kok)) if os.path.isdir(kok) else []:
        yol = os.path.join(kok, ad)
        if os.path.isfile(os.path.join(yol, "text_encoder", "config.json")):
            return yol
    raise RuntimeError("Yerel çeviri için FLUX.2 klein modeli bulunamadı (önce bir FLUX görseli üret).")


def cevir(metin, azami_token=160):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    t0 = time.time()
    yol = _yerel_yol()
    tok = AutoTokenizer.from_pretrained(yol, subfolder="tokenizer", local_files_only=True)
    bellek = {"cpu": "14GiB"}
    if torch.cuda.is_available():
        # 8 GB kartta bf16 ağırlıkların (~7.5 GB) bir kısmı işlemcide kalır; kısa çeviri için yeterince hızlı
        bellek[0] = f"{max(1, int(torch.cuda.mem_get_info()[0] / 2**30) - 2)}GiB"
    model = AutoModelForCausalLM.from_pretrained(
        yol, subfolder="text_encoder", dtype=torch.bfloat16, local_files_only=True,
        device_map="auto", max_memory=bellek)
    yukleme = time.time() - t0
    mesajlar = [{"role": "system", "content": SISTEM}, {"role": "user", "content": metin}]
    girdi = tok.apply_chat_template(mesajlar, add_generation_prompt=True, enable_thinking=False,
                                    return_tensors="pt", return_dict=True).to(model.device)
    t1 = time.time()
    with torch.inference_mode():
        cikti = model.generate(**girdi, max_new_tokens=azami_token, do_sample=False)
    yeni = cikti[0][girdi["input_ids"].shape[1]:]
    ceviri = tok.decode(yeni, skip_special_tokens=True).strip().strip('"').strip()
    return {"ceviri": ceviri, "yukleme_sn": round(yukleme, 1), "uretim_sn": round(time.time() - t1, 1)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--metin", required=True)
    a = ap.parse_args()
    sonuc_yaz(cevir(a.metin))
