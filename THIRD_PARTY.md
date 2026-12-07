# Componentes de terceiros

Os arquivos em `tutorinteligente/static/` incluem bibliotecas de terceiros, distribuídas sob
suas próprias licenças (indicadas no cabeçalho de cada arquivo):

| Componente | Arquivos | Licença |
| --- | --- | --- |
| Bootstrap 2.3.2 (Twitter, Inc.) | `tutorinteligente/static/css/bootstrap*.css`, `tutorinteligente/static/js/bootstrap*.js` | Apache-2.0 |
| Glyphicons Halflings (via Bootstrap) | `tutorinteligente/static/img/glyphicons-halflings*.png` | CC BY 3.0 (incluído no Bootstrap) |
| jQuery 1.9.1 (jQuery Foundation) | `tutorinteligente/static/js/jquery.js` | MIT |
| Metro Bootstrap 2.0.4 (Sergey Pimenov) | `tutorinteligente/static/css/metro-bootstrap*.css`, `tutorinteligente/static/less/`, `tutorinteligente/static/js/metro-*.js`, `tutorinteligente/static/fonts/` | MIT |
| Documentação do Bootstrap (Twitter, Inc.) | `tutorinteligente/static/assets/css/docs.css`, `tutorinteligente/static/assets/js/application.js`, `customizer.js`, `ie8-responsive-file-warning.js`, `raw-files.js` | CC BY 3.0 / Apache-2.0 |
| Holder 2.1 (Ivan Malopinsky) | `tutorinteligente/static/assets/js/holder.js` | MIT |
| JSZip (Stuart Knightley) | `tutorinteligente/static/assets/js/jszip.js` | MIT ou GPLv3 |
| Blob.js / FileSaver (Eli Grey) | `tutorinteligente/static/assets/js/filesaver.js` | MIT/X11 |
| LESS 1.3.3 (Alexis Sellier) | `tutorinteligente/static/assets/js/less.js` | Apache-2.0 |
| UglifyJS (via uglifyweb) | `tutorinteligente/static/assets/js/uglify.js` | BSD |

Dependências Python instaladas pelo `requirements.txt` (não incluídas no repositório):
Django (BSD-3-Clause), anthropic (MIT), pypdf (BSD-3-Clause, leitura dos PDFs
enviados em "Meus materiais") e whitenoise (MIT, arquivos estáticos). No Docker
(`requirements-producao.txt`): gunicorn (MIT). Opcionais (`requirements-busca.txt`): fastembed
(Apache-2.0) e onnxruntime (MIT). O modelo de embeddings padrão,
paraphrase-multilingual-MiniLM-L12-v2 (Apache-2.0), não faz parte do
repositório: é baixado do Hugging Face no primeiro uso.

Alguns ícones em `tutorinteligente/static/img/` (por exemplo `facebook-button.png` e os ícones
de cérebro, curtida e interrogação) foram obtidos na época e sua origem não foi
registrada. Se você é autor de algum deles e deseja crédito ou remoção, abra
uma issue.
