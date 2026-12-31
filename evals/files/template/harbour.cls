% Invented class for the tests of PaperMorph
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{harbour}[2026/01/01 invented conference class]
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{article}}
\ProcessOptions\relax
\LoadClass[10pt,twocolumn]{article}
\RequirePackage[margin=20mm]{geometry}
\newcommand{\keywords}[1]{\par\noindent\textbf{Keywords:} #1\par}
