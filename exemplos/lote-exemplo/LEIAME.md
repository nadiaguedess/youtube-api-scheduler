# Estrutura esperada de um lote

```
lotes/
  2026-12-01/                  <- lote (o nome é livre; vai em --lote)
    ep1-exemplo/               <- um episódio por pasta
      video.mp4                <- exatamente 1 arquivo que case com padrao_video (padrão *.mp4)
      titulo.txt               <- obrigatório (até 100 caracteres)
      descricao.txt            <- obrigatório (até 5000 bytes)
      tags.txt                 <- obrigatório (separadas por vírgula ou uma por linha)
      capa.png | capa.jpg      <- opcional (9:16, até capa_max_mb)
      legenda.srt              <- opcional (1 arquivo .srt por episódio)
```

Esta pasta traz só os arquivos de texto de exemplo. O `video.mp4` você coloca (e `*.mp4` está no `.gitignore`).
Para testar sem enviar nada: copie `lote-exemplo` para `lotes/`, adicione um `video.mp4` e rode
`python publicar.py --simular --lote lote-exemplo`.
