# Captura de tela — módulo recriado do Virtux Desk

Código 100% novo, em Python com biblioteca padrão apenas, escrito a
partir da especificação de comportamento
(`branding/ESPEC-RECRIACAO-03-sessao-midia.md`), sem copiar código do
projeto original. É a primeira peça da frente "captura de tela e
injeção de entrada" da fila de recriação.

## Desenho do pipeline

```
  FonteQuadro                 DetectorMudancas            (futuro)
 ┌─────────────┐   Quadro    ┌──────────────────┐  blocos  ┌──────────┐
 │ GDI Windows │ ──────────▶ │ grade 64x64      │ ───────▶ │ conversão│
 │ DXGI (falta)│  BGRA bruto │ hash por bloco   │ alterados│ YUV      │
 │ simulada    │             │ vs. quadro       │          │          │
 └─────────────┘             │ anterior         │          │ codecs   │
                             └──────────────────┘          │ VP8/AV1… │
                                                           └──────────┘
```

1. **Captura** — uma `FonteQuadro` entrega quadros brutos em BGRA.
   Um serviço por monitor, como manda a especificação.
2. **Detecção de mudanças** — o quadro é dividido numa grade de blocos
   de 64×64; cada bloco ganha um hash (BLAKE2b curto) e só os blocos
   cujo hash mudou seguem adiante. Tela parada = zero blocos = nada
   para codificar nem enviar. O primeiro quadro, e qualquer troca de
   resolução, contam como quadro inteiro.
3. **Codificação (futura)** — os blocos alterados serão convertidos
   para YUV e codificados; quem não mudou é repetido pelo decodificador
   a partir do quadro de referência. Esta etapa ainda não existe aqui.

## Arquivos

| Arquivo | O que é |
| --- | --- |
| `vd_captura.py` | Núcleo: `Quadro`, interface `FonteQuadro`, `FonteSimulada` (quadros sintéticos determinísticos) e `DetectorMudancas` (grade + hash por bloco + estatísticas). |
| `vd_captura_windows.py` | Backend Windows via GDI (`BitBlt` + `GetDIBits`) só com `ctypes`: captura a tela virtual inteira em BGRA top-down, recria o bitmap se a resolução mudar e libera os recursos GDI na ordem certa. Guarda de plataforma: fora do Windows, instanciar levanta `ErroPlataforma` com mensagem clara. |

## O que está provado (teste local com a fonte simulada)

- Primeiro quadro conta como inteiro (todos os blocos).
- Quadro idêntico ao anterior devolve **zero** blocos alterados.
- Mudança localizada devolve **só** os blocos da região: retângulo
  alinhado de 64×64 = 1 bloco; mancha de 10×10 = 1 bloco; retângulo
  cruzando a grade = 4 blocos, nas coordenadas certas.
- Bordas irregulares: quadro de 200×100 com bloco de 64 gera grade de
  4×2 com o bloco da borda cortado para 8 px de largura.
- Troca de dimensões no meio da sessão volta a tratar o quadro como
  inteiro.
- A guarda de plataforma do backend Windows dispara fora do Windows.

## O que falta

- **Backend DXGI Desktop Duplication** no Windows (o caminho principal
  da especificação; o GDI fica como queda quando o DXGI falha).
- Backends macOS (Quartz) e Linux (X11; Wayland via portal/PipeWire).
- Tratamento de "tente de novo" (WouldBlock) no laço de captura, para
  não gastar CPU com a tela parada, e ritmo de captura pelo relógio
  de qualidade (FPS adaptativo da ESPEC-03).
- Conversão BGRA → YUV (I420/I444) e os codecs (VP8/VP9, AV1, H264/H265).
- Cursor como canal separado (forma e posição), fora do vídeo.
- Um capturador por monitor com índice próprio (hoje o backend GDI
  captura a tela virtual inteira de uma vez).
