"""Maskotun aynı karakterle farklı pozları (FLUX.2 klein, referans görselli).

python uretim/pozlar.py maskot/maskot.png maskot/ [maskot/spor/maskot.png maskot/spor ...]
Model bir kez yüklenir; her (referans, klasör) çifti için POZLAR'daki her pozu <ad>.png yazar. Var olan poz atlanır.
"""
import os
import sys
from tempfile import TemporaryDirectory

POZLAR = {
    "selam": "waving hello happily",
    "anlatiyor": "pointing up with one finger, explaining something, mouth open talking",
    "dusunuyor": "thinking, hand on chin, looking up curiously",
    "saskin": "surprised, both hands on cheeks, eyes wide, mouth open",
    "laptop": "sitting and typing on a small laptop, focused",
    "kahve": "holding a coffee mug, relaxed and smiling",
    "kutluyor": "celebrating, both arms raised, big smile, small sparkles around",
    "uzgun": "slightly worried, scratching head, sweat drop",
}
STIL = ("Same character as the reference image, identical design, colors, outfit and accessories. {poz}. "
        "Full body centered, clean 2D cartoon illustration, thick soft outlines, flat cel shading, "
        "plain solid warm cream background, no text")

def eksik_pozlar(klasor):
    """Üretilmesi gereken standart poz adlarını üretim sırasıyla döndürür."""
    return tuple(ad for ad in POZLAR if not os.path.isfile(os.path.join(klasor, f"{ad}.png")))


def pozlari_uret(ciftler):
    isler = [(ref, klasor, eksik_pozlar(klasor)) for ref, klasor in ciftler]
    if not any(eksik for _, _, eksik in isler):
        return

    import torch
    from diffusers import Flux2KleinPipeline
    from PIL import Image

    pipe = Flux2KleinPipeline.from_pretrained("black-forest-labs/FLUX.2-klein-4B", dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()
    for ref_yolu, klasor, eksik in isler:
        if not eksik:
            continue
        with Image.open(ref_yolu) as kaynak:
            ref = kaynak.convert("RGB")
        with TemporaryDirectory(prefix=".poz-", dir=klasor) as gecici:
            for ad in eksik:
                yol = os.path.join(klasor, f"{ad}.png")
                if os.path.isfile(yol):
                    continue
                # Poz ancak PNG tamamen yazıldığında görünür hale gelir.
                taslak = os.path.join(gecici, f"{ad}.png")
                pipe(image=ref, prompt=STIL.format(poz=POZLAR[ad]), width=1024, height=1024,
                     num_inference_steps=4, guidance_scale=1.0,
                     generator=torch.Generator("cpu").manual_seed(7)).images[0].save(taslak)
                try:
                    os.link(taslak, yol)
                except FileExistsError:
                    if not os.path.isfile(yol):
                        raise
                else:
                    print("poz hazır:", yol, flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or len(args) % 2:
        sys.exit("kullanım: pozlar.py referans.png klasör [referans.png klasör ...]")
    pozlari_uret(zip(args[::2], args[1::2]))
