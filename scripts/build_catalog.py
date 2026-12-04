#!/usr/bin/env python3
"""Genera catalog.json con productos (nombre, foto, precio) de Mercadona y Dia.

Usa los endpoints JSON públicos que usan sus propias webs.
Eroski NO está incluido: su web devuelve 403 (protección anti-bots) a clientes
automatizados, y no se intenta saltar.

Uso:  python3 scripts/build_catalog.py        (escribe catalog.json en la raíz)
"""
import json, time, urllib.parse, urllib.request, sys, os

UA = "Nevera-Turiel catalog builder (uso personal)"
DELAY = 0.25
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            if i == tries - 1:
                print("  fallo", url, e, file=sys.stderr)
                return None
            time.sleep(1.5 * (i + 1))


def fmt_price(v):
    try:
        return round(float(v), 2)
    except (TypeError, ValueError):
        return None


# ---------------- Mercadona ----------------
def mercadona():
    base = "https://tienda.mercadona.es/api"
    tree = get(f"{base}/categories/?lang=es&wh=mad1")
    out, seen = [], set()
    for top in tree["results"]:
        for sub in top["categories"]:
            time.sleep(DELAY)
            d = get(f"{base}/categories/{sub['id']}/?lang=es&wh=mad1")
            if not d:
                continue
            for cat in d.get("categories", []):
                for p in cat.get("products", []):
                    if p["id"] in seen or not p.get("published", True):
                        continue
                    seen.add(p["id"])
                    pi = p.get("price_instructions") or {}
                    out.append({
                        "s": "mercadona",
                        "n": p["display_name"],
                        "i": (p.get("thumbnail") or "").replace("h=300&w=300", "h=200&w=200"),
                        "p": fmt_price(pi.get("unit_price")),
                        "c": top["name"],
                        "u": p.get("share_url"),
                    })
            print(f"mercadona {top['name']} / {sub['name']}: total {len(out)}")
    return out


# ---------------- Dia ----------------
DIA_TERMS = """queso leche yogur huevos mantequilla nata flan postre natillas requesón
jamón chorizo salchichón lomo bacon salchichas fiambre pavo mortadela paté
pollo pavo ternera cerdo cordero carne picada hamburguesa albóndigas filetes costillas
pescado merluza salmón atún bacalao gambas calamares sardinas mejillones anchoas
tomate cebolla patata zanahoria lechuga pimiento calabacín berenjena ajo pepino espinacas brócoli champiñones aguacate
manzana plátano naranja limón pera fresa uva melón sandía kiwi piña mandarina melocotón
pan pan de molde tostadas bollería croissant magdalenas galletas cereales barritas tortitas
arroz pasta espaguetis macarrones fideos lentejas garbanzos alubias harina azúcar sal
aceite vinagre mayonesa ketchup mostaza tomate frito salsa especias pimienta pimentón
café té cacao infusión colacao mermelada miel nocilla crema de cacao
agua refresco cola zumo cerveza vino cava sidra gaseosa isotónico energética
patatas fritas frutos secos almendras cacahuetes pipas aceitunas snacks palomitas
chocolate caramelos chicles helado turrón
congelados pizza croquetas empanadillas verduras congeladas lasaña nuggets
conservas atún en lata mejillones en conserva pimientos del piquillo maíz guisantes
sopa caldo gazpacho puré cocidos legumbres cocidas ensalada
detergente suavizante lavavajillas lejía limpiador fregasuelos limpiacristales
papel higiénico papel de cocina servilletas bolsas de basura film aluminio estropajo
gel champú acondicionador desodorante pasta de dientes cepillo jabón compresas pañales toallitas
colonia crema hidratante afeitado maquinillas algodón
comida de perro comida de gato arena de gato
bebida vegetal soja avena almendra tofu hummus
margarina queso fresco queso rallado queso en lonchas mozzarella parmesano
""".split("\n")


def dia():
    terms = []
    for line in DIA_TERMS:
        # cada línea: términos de una palabra, salvo frases conocidas
        terms.append(line)
    # separamos por palabras pero conservando frases frecuentes
    phrases = [
        "pan de molde", "carne picada", "tomate frito", "papel higiénico", "papel de cocina",
        "bolsas de basura", "pasta de dientes", "comida de perro", "comida de gato", "arena de gato",
        "queso fresco", "queso rallado", "queso en lonchas", "atún en lata", "mejillones en conserva",
        "pimientos del piquillo", "verduras congeladas", "frutos secos", "patatas fritas",
        "crema de cacao", "bebida vegetal", "legumbres cocidas", "crema hidratante", "film aluminio",
        "aceite de oliva", "leche entera", "leche desnatada",
    ]
    flat = " ".join(terms)
    for ph in phrases:
        flat = flat.replace(ph, ph.replace(" ", "_"))
    words = [w.replace("_", " ") for w in flat.split()]
    words = list(dict.fromkeys(words))  # únicos, orden estable

    out, seen = [], set()
    for w in words:
        page, total_pages = 1, 1
        while page <= total_pages and page <= 5:
            time.sleep(DELAY)
            q = urllib.parse.quote(w)
            d = get(f"https://www.dia.es/api/v1/search-back/search/reduced?q={q}&page={page}")
            if not d:
                break
            total_pages = (d.get("pagination") or {}).get("total_pages", 1) or 1
            for p in d.get("search_items", []):
                sid = p.get("sku_id") or p.get("object_id")
                if sid in seen or not p.get("image"):
                    continue
                seen.add(sid)
                out.append({
                    "s": "dia",
                    "n": p["display_name"],
                    "i": "https://www.dia.es" + p["image"],
                    "p": fmt_price((p.get("prices") or {}).get("price")),
                    "c": p.get("l1_category_description") or "",
                    "u": "https://www.dia.es" + p["url"] if p.get("url") else None,
                })
            page += 1
        print(f"dia '{w}': total {len(out)}")
    return out


if __name__ == "__main__":
    which = sys.argv[1:] or ["mercadona", "dia"]
    items = []
    if "mercadona" in which:
        items += mercadona()
    if "dia" in which:
        items += dia()
    path = os.path.join(ROOT, "catalog.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"generated": time.strftime("%Y-%m-%d"), "items": items}, f, ensure_ascii=False, separators=(",", ":"))
    print("OK", len(items), "productos ->", path)
