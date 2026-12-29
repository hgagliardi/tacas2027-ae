# Checklist del autor (no va al zip de Zenodo)

Deadline del artifact (research papers): **11 de enero de 2027, AoE**.
`./package.sh` se niega a empaquetar mientras quede algún `TODO(author)` o falte algo.

## 1. Contenido (29–31 dic)
- [ ] `MTSA_DIR=... ./update_jar.sh` desde un commit limpio → `artifact/jar/` + `source/`.
- [ ] Copiar las familias del paper a `artifact/cases/{AT,BW,TA,TL,CM,RS,DP,GR}/`
      con nombres `FAM-n-k.lts` / `FAM-n.lts`. Agregar generadores si los hay.
- [ ] `artifact/configs/base.toml`: completar todos los `TODO(author)`:
      keyword de los casos, keyword/flags de cada engine, flags on/off de
      `reachable`, `winning` y `soe`, nombres de las métricas (`result_metric`,
      `time_metric`, `state_space_metric` para el claim de 19 órdenes de magnitud).
- [ ] Averiguar si javabdd usa una lib nativa (BuDDy/CUDD) o JFactory (Java puro).
      Si es nativa, hay que compilarla para arm64 o declarar la imagen arm64 como no soportada.
- [ ] `./artifact.sh check` en modo nativo (`ARTIFACT_NATIVE=1`) con los 6 configs.

## 2. Resultados del paper (en paralelo, es lo que más tarda)
- [ ] Correr `ARTIFACT_NATIVE=1 ./artifact.sh full` en la máquina del paper (o
      reutilizar las corridas existentes si tienen el mismo formato) y copiar la
      carpeta a `artifact/paper-results/full/` (results.csv, logs/, summary/, env.txt, VERSION).
- [ ] Verificar que `make_results.py` sobre esa corrida da exactamente los números
      y la figura del paper. Si el paper usa otra figura/tabla, ajustar `make_results.py`.
- [ ] `./artifact.sh estimate full` → completar el tiempo del full en el README.

## 3. Subset (2–5 ene)
- [ ] Elegir las instancias de `configs/subset.toml` mirando `paper-results`
      (en cada familia: borde del monolítico, instancias donde sólo gana el composicional,
      máximo del composicional con el timeout reducido).
- [ ] `./artifact.sh estimate subset --slowdown 1.5` ≤ ~5 h.
- [ ] Correrlo de verdad en una notebook y anotar el tiempo real en el README.
- [ ] Ajustar `smoke.toml`: que cada instancia tarde segundos con los 6 configs.

## 4. Docker (3–6 ene)
- [ ] `./build_image.sh` y `./artifact.sh smoke` con Docker en amd64.
- [ ] `./build_image.sh --export` (amd64 + arm64); fijar el digest de la imagen base en el Dockerfile.
- [ ] Probar la imagen arm64 en una Mac con Apple Silicon (o declarar sólo amd64 como probada).
- [ ] Completar el tamaño de la imagen y el disco en el README.

## 5. README / LICENSE (5–7 ene)
- [ ] Número de EasyChair, figura/tabla/secciones del paper en la tabla de claims.
- [ ] Tabla de plataformas probadas (CPU, arquitectura, SO, versión de Docker).
- [ ] Licencia de MTSA y de JavaBDD (LGPL) en `LICENSE` + textos completos.
- [ ] `artifact/cases/README.md`: ejemplo mínimo de problema GR(1) en FSP.
- [ ] Sección 8.3/8.4: opciones de LTSABatch y dónde está el algoritmo en el código.

## 6. Prueba en limpio (7–9 ene)
- [ ] Bajar la VM de TACAS 2027, copiar el zip, seguir el README al pie de la letra
      (idealmente alguien del grupo que no lo haya visto): sección 4.2 sin Docker.
- [ ] Lo mismo con Docker en otra máquina.

## 7. Entrega (9–10 ene)
- [ ] `./package.sh` → `dist/tacas27-artifact.zip`.
- [ ] Subir a Zenodo, obtener DOI, ponerlo en el README (y re-subir como nueva versión).
- [ ] Poner el DOI en el paper (`\url{ZENODO}` en `sec-evaluation.tex`).
- [ ] Formulario de AE: número de paper, PDF, zip; badges: Available, Functional, Reusable.
