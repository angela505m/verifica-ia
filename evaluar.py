
import csv
import sys
from collections import Counter
from pathlib import Path

from verifica_ia import config

config.load_env()

from verifica_ia import authenticity, context  # noqa: E402

BASE = Path(__file__).parent / "ejemplos"
PRED = {"ia_declarada": "ia", "ia_probable": "ia", "real_probable": "real", "sin_evidencia": "real",
        "no_concluyente": "no_concluyente", "no_evaluable": "sin_resultado"}


def esperado_autenticidad(etiqueta: str) -> str:
    return "ia" if etiqueta == "ia" else "real"


def acierto_contexto(etiqueta: str, estado: str):
    """True/False si se puede juzgar; None si el servicio no estuvo disponible o no aplica."""
    if estado == "no_disponible":
        return None
    if etiqueta == "fuera_de_contexto":
        return estado == "reutilizada"
    if etiqueta == "real":
        return estado != "reutilizada"
    return None


def main():
    csv_path = BASE / "dataset.csv"
    if not csv_path.exists():
        sys.exit("Falta ejemplos/dataset.csv (ver ejemplos/LEEME.md)")
    filas, conf, ctx_ok, ctx_n = [], Counter(), 0, 0
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            datos = (BASE / row["archivo"]).read_bytes()
            res = authenticity.analyze_image(datos)
            pred = PRED.get(res.level, "sin_resultado")
            conf[(esperado_autenticidad(row["etiqueta"]), pred)] += 1
            estado = "-"
            texto = (row.get("texto") or "").strip()
            if row["etiqueta"] != "ia" and texto:
                estado = context.check(datos, texto).status
                ok = acierto_contexto(row["etiqueta"], estado)
                if ok is not None:
                    ctx_n += 1
                    ctx_ok += ok
            filas.append((row["archivo"], row["etiqueta"], pred, res.level, estado))
    print(f"{'archivo':30} {'etiqueta':18} {'autenticidad':15} {'contexto'}")
    for a, e, p, _, c in filas:
        print(f"{a:30} {e:18} {p:15} {c}")
    total = len(filas)
    ok = sum(n for (e, p), n in conf.items() if e == p)
    nc = sum(n for (e, p), n in conf.items() if p == "no_concluyente")
    print(f"\nAutenticidad: {ok}/{total} aciertos ({ok / max(total, 1):.0%}) · no concluyentes: {nc}")
    print(f"Matriz (esperado, predicción): {dict(conf)}")
    if ctx_n:
        print(f"Contexto: {ctx_ok}/{ctx_n} aciertos ({ctx_ok / ctx_n:.0%})")
    else:
        print("Contexto: sin casos evaluables (faltan textos en el CSV o Gemini no está disponible).")
    with open(BASE / "resultados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["archivo", "etiqueta", "autenticidad_prediccion", "nivel", "contexto"])
        w.writerows(filas)
    print("Resultados guardados en ejemplos/resultados.csv")


if __name__ == "__main__":
    main()
