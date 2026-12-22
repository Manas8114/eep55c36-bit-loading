# Final IEEE manuscript

The final paper is in IEEEtran conference format. The title page lists Manas Sharma (University College Dublin) first, with Inderjeet Singh Sukhmani (Trinity College Dublin) as coauthor. The six-page US-letter PDF is main.pdf. Its pages were rendered and visually inspected. All 12 references resolved through BibTeX. The earlier article-style draft is preserved in main_article_draft.tex.

## Build status

The final build used direct pdflatex, BibTeX, and repeated pdflatex passes. It completed successfully after the missing MiKTeX package ltxcmds was installed. The final log reports no unresolved citations or references and no overfull hboxes. It has two underfull vertical-box warnings from IEEEtran. The latexmk wrapper itself cannot run because Perl is unavailable; see BUILD_LOG.md for the history.

## Rebuild

From this directory, with IEEEtran, BibTeX and required packages installed:

    New-Item -ItemType Directory -Force build | Out-Null
    pdflatex -output-directory=build -interaction=nonstopmode -halt-on-error main.tex
    bibtex build/main
    pdflatex -output-directory=build -interaction=nonstopmode -halt-on-error main.tex
    pdflatex -output-directory=build -interaction=nonstopmode -halt-on-error main.tex

Inspect build/main.pdf before copying it to main.pdf. The currently checked main.pdf has already been inspected.

## Figures and evidence

To regenerate the four selected figure pairs and source tables from saved CSVs:

    python generate_figures.py

This reads results under experiments/final_research_study/ and experiments/real_calibration_0c5b/. It does not rerun or alter experiments.

The paper remains bounded to one measured campaign and CSI/SNR-derived proxy quantities. It does not establish physical transmitter energy compliance or independent-campaign generalization. The runtime summary correction is documented in experiments/final_research_study/RUNTIME_SUMMARY_ERRATUM.md. The complete claims check is in CLAIMS_CONSISTENCY_REPORT.md. Simulated reviewer comments are not peer review.
