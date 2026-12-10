# Third-party components

The files in `tutor/static/` include third-party libraries, distributed under their own licenses (given in each
file's header):

| Component | Files | License |
| --- | --- | --- |
| Bootstrap 2.3.2 (Twitter, Inc.) | `tutor/static/css/bootstrap*.css`, `tutor/static/js/bootstrap*.js` | Apache-2.0 |
| Glyphicons Halflings (via Bootstrap) | `tutor/static/img/glyphicons-halflings*.png` | CC BY 3.0 (included in Bootstrap) |
| jQuery 1.9.1 (jQuery Foundation) | `tutor/static/js/jquery.js` | MIT |
| Metro Bootstrap 2.0.4 (Sergey Pimenov) | `tutor/static/css/metro-bootstrap*.css`, `tutor/static/less/`, `tutor/static/js/metro-*.js`, `tutor/static/fonts/` | MIT |
| Bootstrap documentation (Twitter, Inc.) | `tutor/static/assets/css/docs.css`, `tutor/static/assets/js/application.js`, `customizer.js`, `ie8-responsive-file-warning.js`, `raw-files.js` | CC BY 3.0 / Apache-2.0 |
| Holder 2.1 (Ivan Malopinsky) | `tutor/static/assets/js/holder.js` | MIT |
| JSZip (Stuart Knightley) | `tutor/static/assets/js/jszip.js` | MIT or GPLv3 |
| Blob.js / FileSaver (Eli Grey) | `tutor/static/assets/js/filesaver.js` | MIT/X11 |
| LESS 1.3.3 (Alexis Sellier) | `tutor/static/assets/js/less.js` | Apache-2.0 |
| UglifyJS (via uglifyweb) | `tutor/static/assets/js/uglify.js` | BSD |

Python dependencies installed by `requirements.txt` (not included in the repository): Django (BSD-3-Clause),
anthropic (MIT), pypdf (BSD-3-Clause, reading the PDFs uploaded in "My materials") and whitenoise (MIT, static
files). In Docker (`requirements-production.txt`): gunicorn (MIT). Optional (`requirements-search.txt`):
fastembed (Apache-2.0) and onnxruntime (MIT). The default embeddings model, paraphrase-multilingual-MiniLM-L12-v2
(Apache-2.0), is not part of the repository: it is downloaded from Hugging Face on first use.

Some icons in `tutor/static/img/` (for example `facebook-button.png` and the brain, like and question-mark icons)
were obtained at the time and their origin was not recorded. If you made one of them and want credit or removal,
open an issue.
