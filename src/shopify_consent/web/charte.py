"""Charte graphique du rapport client : feuille de style, polices et logos, intégrés dans la page (aucune ressource
externe). Fichier de données : les polices (sous-ensembles latins, woff2) et les logos sont en base64 pour être installés
avec le paquet sans fichier annexe. Les logos ne sont jamais retouchés (RF6)."""

# Licence des polices ci-dessous (Inter, Space Grotesk, IBM Plex Mono) :
#
# Inter : Copyright (c) 2016 The Inter Project Authors (https://github.com/rsms/inter)
# Space Grotesk : Copyright 2020 The Space Grotesk Project Authors (https://github.com/floriankarsten/space-grotesk)
# IBM Plex Mono : Copyright © 2017 IBM Corp. with Reserved Font Name "Plex"
#
# This Font Software is licensed under the SIL Open Font License, Version 1.1.
# This license is copied below, and is also available with a FAQ at:
# http://scripts.sil.org/OFL
#
# -----------------------------------------------------------
# SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
# -----------------------------------------------------------
#
# PREAMBLE
# The goals of the Open Font License (OFL) are to stimulate worldwide
# development of collaborative font projects, to support the font creation
# efforts of academic and linguistic communities, and to provide a free and
# open framework in which fonts may be shared and improved in partnership
# with others.
#
# The OFL allows the licensed fonts to be used, studied, modified and
# redistributed freely as long as they are not sold by themselves. The
# fonts, including any derivative works, can be bundled, embedded,
# redistributed and/or sold with any software provided that any reserved
# names are not used by derivative works. The fonts and derivatives,
# however, cannot be released under any other type of license. The
# requirement for fonts to remain under this license does not apply
# to any document created using the fonts or their derivatives.
#
# DEFINITIONS
# "Font Software" refers to the set of files released by the Copyright
# Holder(s) under this license and clearly marked as such. This may
# include source files, build scripts and documentation.
#
# "Reserved Font Name" refers to any names specified as such after the
# copyright statement(s).
#
# "Original Version" refers to the collection of Font Software components as
# distributed by the Copyright Holder(s).
#
# "Modified Version" refers to any derivative made by adding to, deleting,
# or substituting -- in part or in whole -- any of the components of the
# Original Version, by changing formats or by porting the Font Software to a
# new environment.
#
# "Author" refers to any designer, engineer, programmer, technical
# writer or other person who contributed to the Font Software.
#
# PERMISSION AND CONDITIONS
# Permission is hereby granted, free of charge, to any person obtaining
# a copy of the Font Software, to use, study, copy, merge, embed, modify,
# redistribute, and sell modified and unmodified copies of the Font
# Software, subject to the following conditions:
#
# 1) Neither the Font Software nor any of its individual components,
# in Original or Modified Versions, may be sold by itself.
#
# 2) Original or Modified Versions of the Font Software may be bundled,
# redistributed and/or sold with any software, provided that each copy
# contains the above copyright notice and this license. These can be
# included either as stand-alone text files, human-readable headers or
# in the appropriate machine-readable metadata fields within text or
# binary files as long as those fields can be easily viewed by the user.
#
# 3) No Modified Version of the Font Software may use the Reserved Font
# Name(s) unless explicit written permission is granted by the corresponding
# Copyright Holder. This restriction only applies to the primary font name as
# presented to the users.
#
# 4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
# Software shall not be used to promote, endorse or advertise any
# Modified Version, except to acknowledge the contribution(s) of the
# Copyright Holder(s) and the Author(s) or with their explicit written
# permission.
#
# 5) The Font Software, modified or unmodified, in part or in whole,
# must be distributed entirely under this license, and must not be
# distributed under any other license. The requirement for fonts to
# remain under this license does not apply to any document created
# using the Font Software.
#
# TERMINATION
# This license becomes null and void if any of the above conditions are
# not met.
#
# DISCLAIMER
# THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
# EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
# MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
# OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
# COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
# INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
# DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
# FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
# OTHER DEALINGS IN THE FONT SOFTWARE.

STYLE = """
:root { color-scheme: dark; --encre: #10283A; --surface: #17354B; --texte: #F3F5F4; --gris: #B9C6CF; --balise: #C8452A;
  --lagon: #4DB8AE; --filet: #2E4C62; --fort: #6B8BA3; --titre: 'Space Grotesk', system-ui, sans-serif;
  --corps: Inter, system-ui, sans-serif; --mono: 'IBM Plex Mono', Consolas, monospace }
* { box-sizing: border-box; min-width: 0 }
body { margin: 0; background: var(--encre); color: var(--texte); font: 400 16px/1.5 var(--corps); overflow-wrap: anywhere }
h1, h2, h3 { font-family: var(--titre); font-weight: 600; line-height: 1.15; text-wrap: balance; margin: 0 }
p, ul, ol { margin: 0; padding: 0 }
ul, ol { list-style: none }
strong { font-weight: 600 }
.ecran { background: #F3F5F4; color: #10283A; padding: 12px 16px; text-align: center; font-size: 14px }
.alerte { color: #A32E17; font-weight: 600 }
.texte { white-space: pre-line }
main { max-width: 1120px; margin: auto; padding: 0 clamp(16px, 4vw, 32px) 48px }
.tete { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 24px 0 }
.tete .lab { text-align: right; text-transform: none; letter-spacing: .02em }
.logo { flex: none }
.logo img { height: 64px; width: auto; display: block }
.logo .jour { display: none }
.lab { font: 500 13px/1.45 var(--mono); letter-spacing: .06em; text-transform: uppercase; color: var(--gris) }
.intro { padding: 32px 0 40px; max-width: 860px }
h1 { font-size: clamp(2.25rem, 1.6rem + 3vw, 3rem) }
.resume { font: 600 clamp(1.375rem, 1.1rem + 1.2vw, 1.75rem)/1.3 var(--titre); margin-top: 20px; text-wrap: balance }
.conclusion { margin-top: 16px }
.realise { color: var(--gris); margin-top: 16px }
.etapes { display: grid; border: 1px solid var(--filet); border-radius: 8px; background: var(--surface) }
.carte { padding: 24px; border-top: 1px solid var(--filet) }
.carte:first-child { border: 0 }
.gros { font: 600 1.5rem/1.2 var(--titre); margin: 10px 0 16px }
.gros:last-child { margin-bottom: 0 }
.suite { font-size: 1.125rem; margin: 20px 0 12px }
.meta { font-size: 14px; color: var(--gris); margin-top: 12px }
.puces { display: flex; flex-wrap: wrap; gap: 8px }
.puces li { border: 1px solid var(--texte); border-radius: 16px; padding: 4px 12px; font-size: 14px; display: flex; align-items: center; gap: 6px }
.puces .bon { border-color: var(--lagon) }
.ic { width: 16px; height: 16px; flex: none; color: var(--lagon) }
.bandeau { border: 1px solid var(--fort); border-radius: 8px; padding: 14px; display: flex; flex-wrap: wrap; gap: 8px }
.bandeau i { flex: 0 0 100%; height: 6px; border-radius: 3px; background: var(--fort) }
.bandeau i + i { flex-basis: 65%; margin-right: 30% }
.bandeau span { flex: 1; text-align: center; border: 1px solid var(--texte); border-radius: 99px; font-size: 14px; padding: 4px 10px; margin-top: 6px; overflow-wrap: normal }
h2 { font-size: clamp(1.75rem, 1.3rem + 2vw, 2.25rem); margin-bottom: 24px }
main > section { margin-top: 72px }
main > .par-page, main > .examine { margin-top: 40px }
.par-page h2, .examine h2 { font-size: 1.375rem; margin-bottom: 14px }
.bons { display: grid; gap: 16px 32px }
.bons li { display: flex; gap: 12px }
.bons .ic { width: 20px; height: 20px; margin-top: 2px }
.bons strong, .bons span { display: block }
.bons span { color: var(--gris) }
.tiret { flex: none; width: 14px; height: 2px; margin: 12px 3px 0; background: var(--gris) }
.incomplet { margin-top: 16px; font-weight: 600 }
.feuille { background: #fff; color: #10283A; --gris: #4A5D6B; --lagon: #1F6F6A; --filet: #D3DBD8; border-radius: 8px; padding: clamp(20px, 3.5vw, 36px); margin-top: 24px; break-inside: avoid }
.feuille header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 6px 16px; border-bottom: 1px solid var(--filet); padding-bottom: 16px; margin-bottom: 20px }
h3 { font-size: clamp(1.375rem, 1.1rem + 1.2vw, 1.75rem) }
table { border-collapse: collapse; width: 100%; margin-top: 8px }
th, td { text-align: left; vertical-align: top; padding: 12px 16px 12px 0; border-bottom: 1px solid var(--filet); font-weight: 400 }
thead th { white-space: nowrap; font-size: 14px; color: var(--gris); padding-block: 6px }
small { display: block; font-size: 14px; color: var(--gris) }
td small { padding-left: 24px }
.e { display: flex; gap: 8px; font-size: 15px }
.e i { flex: none; width: 8px; height: 8px; margin: 7px 4px 0; background: currentColor }
.e .ic { margin-top: 3px }
.e0 { font-weight: 600 }
.e1 { color: var(--lagon) }
.e2 { color: var(--gris) }
.blocs { display: grid; gap: 24px; margin-top: 24px }
.blocs .lab { margin-bottom: 8px }
.blocs .meta { margin-top: 8px }
.stat { font: 600 2.25rem/1.1 var(--titre); white-space: pre-line }
mark { background: var(--balise); color: #fff; padding: 0 .25em; border-radius: 2px; -webkit-box-decoration-break: clone; box-decoration-break: clone; -webkit-print-color-adjust: exact; print-color-adjust: exact }
.prochaine-etape p, .limites li, .annexe p { max-width: 70ch }
.prochaine-etape p + p, .annexe p + p { margin-top: 12px }
.limites li { padding: 12px 0; border-top: 1px solid var(--filet) }
.annexe h2 { font-size: 1.375rem; margin-bottom: 10px }
footer { margin-top: 64px; padding-top: 20px; border-top: 1px solid var(--filet); color: var(--gris); font-size: 14px }
@media screen and (max-width: 639px) {
  thead { display: none }
  tr { display: block; padding: 14px 0; border-bottom: 1px solid var(--filet) }
  tbody th { display: block; border: 0; padding: 0 0 8px }
  td { display: grid; grid-template-columns: 7.5em 1fr; border: 0; padding: 3px 0 }
  td small { grid-column: 2 }
  td::before { content: attr(data-l); font-size: 14px; color: var(--gris) }
  .logo img { height: 52px }
}
@media (min-width: 640px), print {
  table { table-layout: fixed }
  .etats th:not(:last-child) { width: 40% }
  .etats th:nth-child(2):not(:last-child) { width: 30% }
  .trois-etats th:first-child { width: 28% }
  .trois-etats th:nth-child(2) { width: 26% }
  .trois-etats th:nth-child(3):not(:last-child) { width: 22% }
  .quatre-etats th:first-child { width: 24% }
  .bons { grid-template-columns: 1fr 1fr }
  .blocs { grid-template-columns: 1fr 1fr }
  .blocs.trois { grid-template-columns: 1.3fr 1.2fr .8fr }
}
@media (min-width: 800px), print {
  .parcours { grid-template-columns: repeat(3, 1fr) }
  .parcours .carte { border-top: 0; border-left: 1px solid var(--filet) }
  .parcours .carte:first-child { border-left: 0 }
  .parcours:has(.carte:nth-child(5)) { grid-template-columns: repeat(6, 1fr) }
  .parcours:has(.carte:nth-child(5)) .carte { grid-column: span 2 }
  .parcours .carte:nth-child(n+4) { border-top: 1px solid var(--filet); grid-column: span 3 !important }
  .parcours .carte:nth-child(4) { border-left: 0 }
}
@media (min-width: 480px) {
  .pages { grid-template-columns: 1fr 1fr }
  .pages .carte:nth-child(2n) { border-left: 1px solid var(--filet) }
  .pages .carte:nth-child(2) { border-top: 0 }
  .pages .carte:nth-child(5) { grid-column: 1 / -1 }
}
@media (min-width: 900px), print {
  .pages { grid-template-columns: repeat(4, 1fr) }
  .pages:has(.carte:nth-child(5)) { grid-template-columns: repeat(5, 1fr) }
  .pages .carte:nth-child(5) { grid-column: auto }
  .pages .carte { border-top: 0; border-left: 1px solid var(--filet) }
  .pages .carte:first-child { border-left: 0 }
}
@page { size: A4; margin: 14mm }
@media print {
  .ecran { display: none }
  :root { color-scheme: light; --encre: #fff; --surface: #fff; --texte: #10283A; --gris: #4A5D6B; --lagon: #1F6F6A; --filet: #D3DBD8 }
  body { font-size: 10.5pt }
  main { max-width: none; padding: 0 }
  .logo .nuit { display: none }
  .logo .jour { display: block; height: 54px }
  .tete { padding: 0 0 12px }
  .intro { padding: 12px 0 20px }
  h1 { font-size: 26pt }
  .resume { font-size: 15pt }
  h2 { font-size: 18pt; margin-bottom: 10px; break-after: avoid }
  h3 { font-size: 14pt }
  .carte { padding: 14px }
  .gros { font-size: 14pt }
  .suite { font-size: 11pt; margin: 12px 0 8px }
  main > section { margin-top: 28px }
  main > .par-page, main > .examine { margin-top: 20px }
  .feuille { border: 1px solid var(--filet); padding: 16px; margin-top: 12px }
  .feuille, .etapes, .bons li, .prochaine-etape, .limites, .annexe p { break-inside: avoid }
  .bandeau i, .e i, .tiret { -webkit-print-color-adjust: exact; print-color-adjust: exact }
  .blocs { margin-top: 14px; gap: 16px }
  .stat { font-size: 20pt }
  .limites li { padding: 6px 0 }
  footer { margin-top: 16px; padding-top: 10px; break-before: avoid }
  th, td { padding-block: 7px }
  small { font-size: 12px }
}
"""

# (famille, graisse, woff2 en base64)
_POLICES = (
("Space Grotesk", 600, """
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"""),
("Inter", 400, """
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"""),
("Inter", 600, """
d09GMgABAAAAAF3kABAAAAABCKQAAF2BAAEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAGoFUG4G7JhzaJgZgP1NUQVRaAIceEQgKgc0IgbB9C4ksAAE2AiQDkl
QEIAWEYgcgDAcb0/RH0G37uyVI6k5Au6pqljNRwzZFlvXrzQRxmre/fVSU09VE9v//f05SkcOmSNpuM+BudKQIC2OqMgNar0oYkcyCbgrG3i1zZ+DMER55
uM1GjDmhbS4Xn9zSRRuwC64ZN9Mpgey5LZJwVgaNCbfgZRitZCVjaMH50OkQDmsp6dK4goIDuw6nmbxDPjcTc4XkwoZMFGiln/v+ej+ZUNudlZDwbfBzXy
y8ll/rd6fDv0KYftHl6XK9CUSpQcNLbku5bb3XY1RzP3phzL/6VTabfYGPZEknTYIOw2Ryz8C2kT/JyctDaAf0byaTZE9kdZXxYRct0dNFCbegNz/Pz+3P
ue9texvjrd7GHGOMHjB6IDwfg/58ysjCKozCpmzUWYWFUQyxMAobsbD7hw4Pefs3x52OyS/lLirmOjZmt2Fmdrlm5hjGHM0w97hjzqFxh4REiVLc3bq0r6
ibdF3+r//7R/h/nrX+c59b1f1+zwSAZVjFsWYLpICNnBVh2agIySRsJNBr/2ttd+CVUIh4KqKJ3DxFGiGJyM7OP3tnQoUs3Ox9m1aoGoPEaAwIWUINEARK
IKTicqof5yMr6tuWFXllyCN7sq7BsmgJLIS9ElCGS2D552M/aPetqUMyj0TPJGjiJXpiukY8RGgkrZsR++f+50bfI1ZiokRCJmTRNDX8z+7fVAfOiTal0b
iy30X8/g+oJwvbNpm9uA3p0gmZHi+hmbDfkfRK348AsGQyaUhASHlt+jNylqN3653BDnayl+Nx9WfiX62vEHLmnEk2W4HWj36qWoCaVIJCIGDELoIeSOM4
DnZXpmbpNpdbxPIcIX7pIHmcLN+Z/Eg5R+mty23Uu4PlYHYBwotY4HjGgxBLIE/3ImS5XIAw54yccSBPhrx3pJxx6XsbGhuEH6oU8TPjZLLkvQ/C4NNPk9
e+fU5v0nJk1W+FQhg3SxQTbnnciodwOGXg4Wu/V7sngGoTllc++SfCoBXhdnvLKAnUd0V0rZPl8RWqU/8/nZ+tru5/R+tZ1CoA0DSfy9rfY8UZX0+cIy1P
iLw/QKAfhKJLyadnKAGLOk2Roq6XwDy1BYw9EDZWD0nBxhoc7m4kA+DxfDJ0+vI6ZdlOXrCqY3/J6hAShyN4RRASHr6/N/numzdHU5qF/Ctt6W/TqXprQL
s/nSgTSjSqIYtQwDz271Rp7LOz1IwpHKRXwiRWeAzWq+rQR10LwAI6ls0CBWv+3k/fM1qbPHC6HNVVCCVEISr3vj++6zvf0D5pu9PdwRQjMuEITfOEa9zj
/N+d+PK7y9NARuupmqmJijgRFedERFRU7H2XsWngo1KidNTF11+NAsEC8HGEAbEfOqgBehYH0+UB8ywZlhYBlpk3LDtfWKvosDYFwPoWCxtcImxh1bDFNc
LudBf2sEewhhpgT3sG+5IO0rcskNGEBpyYiAGnmha1xouF48ejJiwBBRHgdOBgiJlq6mnGjZ+w+NkhnBYCB2qmFP2BD5HoIOaeIeCDoIeAGw+CPsOFicCA
Biw1IFEM0Uovxkm++AVBIuB3Nei6XRaYv+ITFmQAghhobk4kGvUEwCNv9/ON/9vSf/ahm/6hTidK4mxFshg+7BDJq6sDOfFpZ2bAHVVY2NmrJxwtpgC7cm
mAnTzMQjy0DQ2SMPChx7WeC1aSpyXuW8HopS35OxRoEBBRcOyCTtPAUUcagYDi4bApn22wUrHmZrFwcoJyI4Z912EMklOyN2aCRmB/aZo1lX15cQfrbGvN
DWO2qjzQYqRCEw8tllhEbQNRlkzIDTtFb3E60oPqKyfCr/heeWY9pnX71rUB3ar/SfQfVcF4bfpp1aQh9F/dzBLY9Yp92H89dcPGxOqG1NIdNpp/lWxWLl
tRBQQ+Hw2c5YJLL7mc2OA4pm7dAceYTUftMGYaV6WVU415b8EY/sEAk3tORUr6WzpxLWVkd8XRhD+If7x90S0L2F19TFdKoxnnBqImD7KipyRW3UUX3hXE
56XfhS+SiasW9S6j+CQQcSokCADqc6KAs2HGgBWVDYi0NwmRV1boCtEq9zhByE3+0iQLhOQVM3JeuWSHS9BfQPXAPToR8DLxcIYVXeSwSe+DyyUp0jIJXL
LVXytYu32+vHGtZy1wKRcwnxu2oZe9h/ir5/nZpTvfm7ROhYIBqBtJr0i/T07FEJgBNRLsS1BNipspEWqdwl8QR1X9/Uw59lHBlQuX/AiZqUVTcpBhZLg+
J6lGEqKkvDZVFAc0AlNSDhEEPWmpSnkqy7Hm6OctKoo1UBq7j+qqpZB6HknkJGIkXkAg/SrbEtGfEYnskwgTI+oC1EkPpsq7pGLoA55Isako5TVrwUUQG6
w72A7EBgtiuz3dVGh/fqyavpPJUkjdyItDv6hS2rkEUnPe+/KOs+HOH4diStFSuJHje5qZzZESpamqqHpUnsO3oo7a8o6VqcqklOkotSkaGjWiceBQD1VB
9ATRk8K9utzmER7Z9qoyW9+9JFJGqR39Ly1Cal+0slArWu0I+ZijtjxWOpeqVcjMUkiNRERku5vbUXGv7Dx4B9Na3sSNN4tFY0jzNrpal9IKPSvAKM5lNB
OEUfFXAo+SIhfVUiiF+k0hlLtCKtRj6NZBpag09ZfKUHXVEOY8Ym7TELGvphjgTnWzm9zoapc6H7nPTKNln64rzs6NADW7wpMGQW7abtDKayvcHUu+E2Q6
s6y2KuFI9QrlRVsGnpzWtXX9TyovA2XH9CBLWpYf47AzQEovy/utN79JK7NBtT0ywqL8e9Dh+udfCuT0jMBpwohEi6XTX38GecZyd9BRvipdFKjWTbExyI
CQAjnx6TJIaRmbZ0Bg6AAIkJWQONtJUyssx899VvhRsEABZK+GNFrXiFZwlZLbQjYDSS1Iq0UIqCQ4zLcxdPkWes83Qre40mQronvkd+EsH4fTntuj5dRV
N3bZalhdPFqNn5N5I+Bh/kDRs7x2yhbWQbJUyZz4Iw+HjZ9wiYtdBMq+4MAJ0ET0NisvrqwcqlJNhH9gGUD/Zru8vdu4zZWSz+UnH58fZ7DqyK/NueRtLl
f7TxrIYvjJsZGPFPYYIodyKeO5nPU7Ht1/tacW+EqfgRu5Ots5qFMOeKAsL9+8Xrymf21gqsidkzQTWIgX/1ZSINTAsdyoeEimkaa/OIPs1kWF/dYXAGxM
DbYV+PyK83mz31TRoUIua3mehhYDpgncolpkAZRooDEsX+MR1d7ONgqnfnyHUKJe9A8dAhbI585AgyOr8o1t5Cyy6seLZqiZvX9r31bopBiwAHDLHF5SJD
02pfZ4CRtufdzftN8VxerW/fglDgJ61Q4DoS07JLm2HyHj/c66Iwxq+CUHRibI1ho+PoWssZdb5RUoPGInbYKWP16fpK082gcgONT31+HmQw8iQMp1CF5t
OkUrSTZOMkdavId0B1OplHPnnbzJJnvNaXl26CG/+tRjiYX0cjntE47l32uaR7J0HAfUZ8lpGjPd0ufL3DZM7rH3nL2Jnn7WJH1elQfaLVeXdwUg/YL0Pe
kbPPZNNJuLcVWf2618Dgjxo0VCJlgig++KTwxkOma41s71rNKD+WJFGu0O8+Q9e+tsftP0mylTj6yZED76wLyitlCU71mIExkiW83T3a4V5jHPovm77U40
Mr82rj7haAn7HW+OTJsKgn1WUqbWWdYqbfS84F7V2Rlx+BKwvXpWwmaSpo1WNbK4F3N0RPADPRvk5XQ4BzPpr37VzWRSPep8hb6x50K0G9YGfGxCJn4xk5
Tsmd+Aa/LKlAncEHdkVM2jYepfcGkg8gbjWt4ttkkVUTQ3KbcWb3i19CO8K6uNT2vq5Nf6egS0uWGB7W1MZAebFJOzK4Rquiyle92W2ZPqNe9ZDVq0vtG2
17TrHe370OjQtyCkPzdC+/c19hQIBV23Zybdd2gheiOanWJYFvApHXmZqMvCUDbWcvAsF65mqGtOYC2K7+kmdjlI+eXBpgC6qWDTIE0HmwHdXFTNQ98C2B
bBVgRbMeLKCG4VVGvwzgG2HroNYJuh24JLWxvStnWSrB1bDrGzU0/KG8a0t1GS9neeqEMAO4yuI7h1NFsca7J3NoNU1QlYNaA7CXYK0mmwmkSc6/y+AOgu
gl1KLy535bxWLdeuA7obmLqJuFsou11cGRyNFvDoISE9wqvHBNSApie496yY+U39SdtLvNCwfArqNV74ga32/m42z3nBec8HQbL55csLyw3FQptGzPI7aW
vJF26SxmDCcL1mOYTfNbMI3VeP5iehhB9ULayKUs3brLCaJddUJ3kl5QWTFZgw7PeASHgPYRzhSsaFKxlpiU9j6LxgaOTOyJ1xzXUIyyt+N8yGcLpmkwJh
JsdRoHgKIuITfa4KZOBPbwcDJtJq1cxkxYX0DqFQNHCkR88OUK1CuUU3KF7Y/NbbWSYarZc22kDq/s4nvygyrK2OnuICW6y+x33JzKN3UtLl/XE/gPjP/T
O6x3fv1OJ+deRP/xQ1CfZYOHLCY3h8U7yghK2Shq7p/VMt7+8ruH+Z7v4Aac29tan7LTgJgNbe+2z7wFU0ISkLnHAHARX2a/efrbj9RaRQJogPAyEZDZzc
6mTVVVScFSYGf8+pkiXvmNi3ZBlaIIGPBjiAPfrnYRMHHJYolA8ZkYUxGO+Td06b0o5UV0d99YtFOpqfarzpFlntZpbm/jyY5Xk3P3IiuY94+qXOoHGn5P
NbvEyYN77PbzWpFVNqYhbdjraPt+7xYTq+YieTjB+jEKhAS64zPB3Y0wc2CPs9qSNn9xssO5/Mm0SPP14CHiB0RJAueTjxGOieUsSaga99dqVni5mho4mj
hH6QQL8uiVphE0TlBn0xHYh1wgyQP4m5N0vk88Dw/Lu6E4+fj0MTZ6k0mWaSmZo2XVwmUDM0aMOhoDu+5Hvzjommj+xkspg+PHeFW/Qn7VLbrn10QToU9O
GvS+Hkh9GBs8+dwkSAhvIjAdie9jy93+7qCg9PzV3XRdh1fHkUsMBp3SlUfBwod7/aqibaX9ImNNEmLaT0e6V2mY6eZwFvycDL6EZtO/uel9f0cYZ98Ul/
flMjIXM21+EQ7dhu06ltv6UNma3uWAOMaM+Np9coZGlcyqivMWDA6stucif4yKxI9U0EXxNJyHygLRUtzXPSw/r92eueHZ42GvwdN53IRKfyVT4ul402hC
/5MkpLnifoWdULLN/mD+30RmGcS3lME6JUe078H2t8fekdPUNWunYbEPZuRtJc+pYN9FbxY35PC8rtx5j7WC7iIbh6jsnQfXTXuD3QpW7NZtkk+WWs1rvf
hcdgpnyNRyulZuILmyieYaFPeY1ixwVObcomzqQrPSLe6TFwupycNiQiAO+K8l4MdECKRQgSWnZxAWpzTUtKiRNRdQiOU/UlroXgkJjly1ocHvVieOlppW
nI/ik36K7PQOmPfmHWsn0tBMjl1IEdTV1eginZzuJhC5gcTAPvvoGemeb7PPhe8Mn5U64auRO78hRckxIa7STH3KmIMjsbIifi0xCE1GpktQ9O3KmujQ91
NmDq3ta2TM2ZL1R94uHb5nnwWBIZJErf3fP6VfJj6q47Co92QT2r0vPNTXTZIxnvHn6HfdPpad3OP5Fo7WMPE6KUxO1a20zI5kjepdv3SdRNvJzmaNotoe
iq61hAY1Opjkxz5W2+Ew9zIvoOnzNcWmVW0NJEtowr7X7Y7Z8EYIXcDtzrIK1SsIY/bGQB5EpVlI6dxoi/zxZi891J9oJiESBQA8t3nY2Q6+ElWLcQ33lb
rtYErXuvvFOU+SMWUpHv9+CmZgpU74wF8xLYwMipb/rlN70L2zR/XLTTP3bddRrnrMcf1pWcHV+MGnlhLZx2/VA85BZsJoNERjUt4haRf+y+D9WO+3/fMk
Bem/jjhKi9z+9Zzb+c/0SYPktuXqNuIGrn4BWbXPRcek61R8DxBFb1t3tDZNwViRqiTR5aXLlJm+Ao54Gvgex70/0OzqrK/PwVy303IlqQ8N1F1W0XIfcR
C6nMRFXfBTFU+Tp5UP1IILt1eDIv635qvblMYtrvlmcQAz/wNn+p8vPwheetYw/6o3YIZp7H1Wp7Qng292P6VOfHM3aP7yMTo5dro/f7Qu2AT8pdLEtgYG
AdanBlq+pTqYEX6v+k79XHPWgZBNnUmQ4H9jGCFCKmVTggqA/DS5q+MOk1YwdaUona7ay0em7xJsnythoJmWTzL6F5AwNofZ5B7JGoDWgZzmhPOfNqN81E
FhE/StTevkWnjZVlej5hYA2SZ/5+JfODkqQfnyE1YxDju+Rz3/Gt/fDDx+nmzOfBIxce+5Z6PM6Je0zNiXHZSueedHgQmHfqHk9kAQlOX7tHWF6vqI3E5Z
64iD2SYR6kjuo+WeDd7HfVzCzpu4/tv/MFVtPGIEmPwncLnuPt7wzBq8eWXc3fNySZGCS7HOx7Ad0dS+GL3TwInJ/uDOj2hQ31pDcr2hOKQUoG8YEIofPO
p8bz6xs5wrhUE0f+lI8iLf8quTR5lFX5qQAVriJUpOKqGMVTApWmJp43/ae+uT3DtqR/eziaqpZ9VDZn/FvlQMxAaInouEF6RjQP4VAEG1q0OIjXBEcQD9
kl4iRJhlKk8pGmBdRSf7QBBkKDDEIbbCiUZxSV0cZyNc5sUgXmamSeQh6KFFMrsZJcmTV0HPaRqHAAOugi4pJLfF12DVHrJnTLbQp31DG55z6FBx4weegx
hQZP6T3zBnrrC0VfIwMkKcqAygVdgCRHFqgUyHFJmxamy0Ccex6YTJnY88yCKbBgsqxFMhaVjaHo7GQllMytlLCw1HBIaeHxpUcQWGbewsrKR3Q5+Wpcbm
ThNYsirOb5S6hFVE0aUByvBsXn1ZASeY00P+dQDvweBJYWS4mlFZqokVDBrIJZBbOePCuVJ14tWVyzZcmWKJEmcUPBWFosLQs//iz8eDNzx4oQKUIkJZYW
S4mlxNJiKbGCaMXwFLL8avx6T8AgaWxjo4kfBo3bSC/2qMyLqdiaXepPDS1JdlBXo4MJf3kKIxEuXEimxCNHolfRq2K+/0UrQyYDqt+hv5B0v+c5DF/e3a
1M/9uN2GOfABWOQpUuwkzhyYiQ8ict/zlKevuCrhTmAhnJsF2NkoLiwouZSzR5ASWJwvMRmyYZITWxY9F4wYITjF1Bwb0rKLiLYxctRrQY0WISPi4tWLBg
aXwSBBTcKbiLFCpMpFDWBI5Os8SSHRQE8YQeT8G9K7qCgvtYcXuZgo27ROEas4kwovpUjlIJIkzUg2JcGqkHzdqcIUXJFA89jroIer3PvPi8gVVT0fMjfW
u4zH94bT/8/PPJefmsAaiuerfa5TjqLDurEOWcyM15IJUenx27GrrA8XRRq3+/GQVNvNYLDqM97CAYaBQUGIPwKg3zBhLqY6oqY+pqYuqrYRryuN9inpWC
7Sy9gmOOi3cpEzLyeqK7noZvvvRGPMjZdpYK8ZQFwID4nQBMoWeAxDNQ3Bks6wz5oqWyID3JFs3ZMMh0OQE44shwWWSkIDJKCskVQcbwfzYWslhOAB6TGc
dhfwIIALoAD35T+gwYMmLMhKl99jNj7oCDDrFgCcaKNRuOnDhz4cqNOzQMPAJPRF68+SDxReaHwh9VnHgJEiUZNeYcud8tuR8q+qBJyx574qnnXliNVz17
7Y233nnvg48++eyLr77ZKH+MhzoNWrbQtrNgv0mx9NVckZGKty6XgluVoQrGxlUJN4jD5ZF8So0WdMulLXbpRF31yrQ2x9yYp6L5FlhokcLEeO4XjW5g9s
I++8uBntb1oGfLHnviqedeWD2sMJZ+LDYGKvSjh/nIB4AL0E9+APwJ5tHAfB+02rk822fZCuvo6Ojo6Oi4kd9P87CtwUvrXyr2iLhOD7dShYf3r3gp1UfW
TtxOE/bEZDhXXMxzYIfuE6ii7g056LfG7+wsud/b2rvRZ8CQEWMmTO2znxlzB/YIrnvcR0IBGiaS7xPlypOvUKce42bNueSKGxbccqfcHZ8hozSO9YLxLi
PdgrM6y/OYFeNWXk++t5ar8uQr1KnHuFlzLrlhwS13yt3xGTIqxicgaw9jVzWCX6PsK/2T8V+/+xq91MAn1EHc7UNP9A//2J4fxh4+bl5Xhx5E15V37uPi
deW6bXmnuuXCQfIwrgu/Wq+mq36QnWZE/8yrF76++sHLK2vWurzU/8w77Y6Px+tnWw74Yb38s9zkj//K9Ok1wkjPBFwunESKTIyW+lEaYBB/o60RWDnOtX
QHtZW62tr93jaeeqGtV7Wjj3/D8s0PCRUK2QnRB2EQQ4gdiG3JMvu6crYEUsoFUAo5cgKUNTN5pCHJ8loyWJlVbcbD1ZC7kEVQ0xJk3W/T7W8E6kC6OQHq
VYNGR8keFdv2NzTXhwEB7LrabqFnj71s2bHngIaOgSlAoCDBQrCEYgvDES5CpChc0WLE4uFH2qYEpBO1jL5lQpZsOXLlEctXoFCRYiVKo2yTDY4ojzVwBb
ws6x3IwU2Qm/kQC46cOHPhCg7BjXtBfm6N6PWzhG8ceHh4eHh4eHgbEoHEHYAgSrKiaroRD7HX5+9uuGGCjKDbHUAmSrKiarrx+spvPaCNoNBOB8k6xIIj
J85cuIJDcONekD12GELQ4CYIskHfIiRZUTXdeP1K38YiMfEGQxmmGZbjA/BESVZUTS+j00ETHWLBEowVazZs2XHkxJkLV3AIbtwhY8W96sxDj8rja1lSSI
0CmoiYBENKxoWcK5aCkoqaBkcrReoTEkFGVmWVWWX1gTVfzI2TkZCFtA8Bn9g/Zz1nuVGSt7GJqBkVmFIXpWr8Ho1hF7+aNX3f8WmpQgYZyBpl4QrnJgGo
yCikR3WXrTnspcI6dvBYeNqZQs86xqKXWUpaailO2r+bkimtvhkZ2FmFUZyALNF65nXP3VaXxAFZNYJRA3Rrkl2UTOlRS16a9Rnuu0/UjtWZoIdhxotr4n
PnUXM0O+QN2W61O8n6xr6HYA/bC0z0GTBkxJgJU/vsZ8bcgQZb48QDChpGKYtYqx8fRZ1zwY86exZJcg1MCFL1WGUF05/uMgNuY+2pUVZHsmKIJDnmbDyz
K4jdffzeMjO5css+tJPb/ZFf7IouP1zDFp9ahl0NoUK4qbIj32guADhQQSbIb2jX+vxW9i5YnVDvfy/dCCS/+JEum/XVz1fTPWFLDgRFTNLlk1pWWSTQUR
pYS6ZjOseyz32GLwQL75EJyWDWe2JSApjyIQiPBP9JT5QPOq18m6Rm36kJApD5s0dA6i9odhrNCnwwz/AUT4PokhxCRo6lpMbR0TMwMjHzPgapO01vii8/
FoFCnorH2aYq3n8/ejJYSAq+yTavU2lrWpUmGiI99RBN/0AdHIJSGALpnFH0+Oi8GD3PrYFWKwU/vf70+ae3PKVN1C9EVduwlCL9b0p6vjWdwQwIDAoOYY
VGRsXEcqN5cQmJ8fykZHYYJzzisCBFmJqWLsrIys7JzRPnFxRmFhWX0AUhKzMaiGeqJaskGWWOOunaUA+39naWvv2dZ+h4d3hU23Vh081NRLykH8+THF8x
O6lJ9rU11rmrIUmV1VRbVdVJq+9oshpqrLOepppu5qItVs1OHc1rO9PZap5iF9glatcDcuRwa1UJCBzP5dsFQulPI6SsiUf9eL2d6BzJH0tBC551IQtd2M
IXschFzbboxSAkRRUF4pnqYI66Me1vjLzjXeFabbV0c18AN2JAVvxf/sO7D3/wo15l/GWX2TvNHr6Iec9myn+ZvqyASIz6/H3SWX+ePw+cnWfZmXZGnZQT
fnqfDPX1uB1njt2H7Mg9og/SYbPvO616WyZZ4qiDzzwan3e+vcnKjp1Dphj46JFqWxSikNu6Wxd0CDlLX4XAhSjUOfFWXppBDuTZ2hrucUumhOgsuDlMUz
QSGhIcnHkLxM5q04W1Y3XbLdlqlL6/RHgLQtuNu3HMIG+UFAxSH3ry23wpEBaFIGVFA/GJQklRJJeqZVumwfMMoBguvqwDn17+0FuGiS6zwCcjDz0/Ql8G
gU9oHmo4wnJp5aPLJR3iCFscQ1YsEqh8qNYABCqtCJ6/gUClfP/5FAhU6uU9L4JA5eyipYa+HIFKzzc+ixWByjWu0UCg8g61ExCoXOxMBYHK46HkcJAaLu
KuCXElNYH4YSdIOsCtcOlMl8lvD5otaDF0hN6+cnPrwwW9aTBvdyhFNsGxQF7U6qyUpO2FfQUxKi1bm6Y0snrU6dDUap3f+9pqpMY6Mnl4G8zUdIQdg5Wi
6lKyJxVsaJiIlP6iChaqfQw1DBhuQaTKlJtpDceiSTC3my1sRlFiboYlLAPCWTDSHK7vIJmyB2rCTxGOSQ5QZ921JnYAqkX0H0BrR1BfDa8oarAgYQMryL
ChW3gxEYXZrsLCIQiAHiFf4qY9lrx5CIgBM2adUPxLTHRA3ndnINSsQMLpZrCjVbCKlOZkmsOjX/aTPCRlWLJJ4cJZixAXXwIldKGc2qRDin9aA67gd1sd
vlBrSqnCobsFHe+737ZySkQCzqv2+GQOvah+S13iAuCMRlxuq0OsE0jtrmLwfpIhAZgmM/jTwF9ker6cLejzQzAlbNE6Xhj0xd4vj4S9bsAjYbdj8EhobY
JHQB8ofhRgEQu7IyEMQbFt2gHGrdgfYUzGIKAYKysEfxQ9gh5BjSL3p89HiJApAPL548cSYQmLXVOUbmshd8GVDhM3cuWFC9TD9maUr7neMub34joLnZ+J
td70VjoNhzFpS+rcUmS3qMvZmwU5PlCao2N11d1MpLnO03X3/42BX5uPSUgObeRKxbPQIeTEsyGdXWPlB6MYdROi5/ei76+hPHDLeWo7rLPMQjOMl6ePLt
Rfn84uRij/CHzPGuqWqt7ojM49nHK0xbPIyuhEOPc5oekP69fos3DWLttzFs7CmTtvQ8TCLIIkX8Qpc+9ds4vBb3DS5+unScQKZ+HNSEeZpGZh6Whmhmah
z6vnOdNZolnMU/NgM8R0vN76ajVzn7GpexgrmTWrk44gbTBdx2GcphI9dyvEv6c0E8mMRQFJYAMCOO/j8GYy7dykpxSeQDalo56LsTMHpZkBypCoMgtNmG
PtHI/lbs9/CzDPWf0co3JUG/gX6/FDQvpgdSYCPcDcxtzMXM0ENEo9VKCL6TQdpO20lhZTM8lPPK2Vrl155+UXX67Ww3q2cFxOZlJMl7Od9TK7/Q8wzyxZ
MOucg1HOJSMli8ZCRYS0MZIJ0U2Q3P4lrz9avDo50tdeXy5O40cEknHwRa+p+Nlq7m88/+bxf28+/6efv3z/1adf8LHPfvp7P+qdfvLFx+/OGv+Zut+KhX
tN3aP7fCiYzp44fImLWvAoI8xtqw1mpicG/yHZmUi0Fb24sjZUl1VonByZksTo4syOdaWs/leUtSr0U71sDx2b161cssmNLqvUEovspqNmDUuV7V/IDGT4
uMjc2NASY8KDwieCQMjggLNiREEdhWiZ/wnC0yVLmE/MiLlllzFlwpgRQ0aQuEQkONR4BxN4VhmlSD06bm6ZedElptGjeBT4lqfe7CzT4OK52tnZ2dlZlm
VZlmmapmkahmEYhs1ms9mwfR89BsujbPByItJaMvBzzjknSRJJkgAAmJlZ3vhSNlBORB+dc845SZJIkgQAwMzM8rZKsSRJklI9HKAkSSRJAgBgZmZ9JEmS
JEmSJEmSJEmSJEkAAAAAAAAAAAAAAAAAoEwAAAAAAAAAAKDhxzH77ve6HWEch0nCuMw6dcnWf4B5ZsmCWecM6tKsTrkCmQTiRAhGR97eJi/t2O2TdrbBPt
nIlstlWdiaEmBMnv6BBNlWpJIkSQAADf9aLEzV0eIgHsjDdgQd5kN3yClCfk7e09Xt6s7s2EbWt/bVr3zipY2/iAWOPNzgC5//jFOPwd8ZbbrYqY412mAm
gvfP1P1Wv9rVrHKjG1jnGidZwURLXNSCRxlhboucZaZxkxHAf0Q1dKfLnepIp+utteyE8YuKFT2i2P03jO3Bbuz8qnZgg+uabFUrWuaSFz3WqCMOOduCZp
5uckLwZ3JPq+tqZzrWSH21V1954tLiF1Fg5HC5Zcuab8a45EjDf0SGzxrp7MxIlWKXP+HixhlzpGHmstD5zjDlxPhfiPWgG52vqgMN1pWsqorKLLnoWFEj
hsxWUOZ0yZHAT589VeeqMyodUG6T1ZZYaJb8wMmqDDztH8Q3nphv3JbLZmKRLfpmYhu/5n7j/3Qi8lbvcSLytvKTJJEkCQCAmZmlbeQRbbyItBYGB4BZY2
uchxDT8ez24+amujro5lx6o4h3zTqPZ/I5B5t2/NVZEE437VCfh2Zg5s5APu1xnwH1fRDHfzQSllLo8dZpbh9dJU2JpZepOmW0qb56jnvxLlUnvcsnUQl7
7TBVJ1y3I7YMyltTddyljchIKDWm6phzNVoLKJtMxVG39pmiSJRZpuqI+zcQnH5TOSyR818Wz3FCVk417mX8jdjfZ+fk5uUXTCARihD8A/m/iLDkc9Q284
fAF4/ZXp9F2j6ZIQ9V/ZMUgMNpq25DZfGj5pI5Bj57okaFdQpNkaeHVjIIrHA6BAdhIRiQ8BCwBdXV0WboRHd11EydRH0dvUaHeErHqNVJMqXTrNXBzNS2
Gk06pR1Qq0NWq+PAB+vkUqsdVKuPo7I9t5dojAE4rrSsJZHRhXtjzuYgxIcJsMeSGnryV4t/3fNe9LJXve5NH/oY0pJ72zsETUmQjIzyLkvz4VppquueoI
NCCrdKCf4opCWhnGxX2Z0u1Ih9v4cglHG03asjXxKvyxD+DoGs6KUTYTABN45PZmB675EM34kyoh25Bb3NE4BrLjM6uP80+QF3nb72XMuvyKvt6n1VXn5f
LpeYi/XifVGe78/6s9tJPvedhuPOUXkIu6SDhuvKvd7V9uWzBIsdc7jZTdn43LevkviZpGySf8pceSgcFlMyMm1JVymU+G0qUqnsYkWy8v9fDe4Rjyy+OJ
Sa7P0B8cme4IkmSV2sP2ISX2OSg4jOtn8R8fNKbJFaEX4Kcc3D28Io8tDhDUNb8DGCnpmLSZYIGCAfQnnHRw8YE5+Xkpk89xydW4YjNfKE20UJ6FuTK8ni
LLm6TeWdK+uYyE5dTziVvSj5JQxBjHBBfJnoqcMoc+j5t9T4tpP3vfEP+Wa/9DO+URTOl9Zniz4d4uOEQ+e9867+4Jv5r/mCz9cR7Wmgt0nYhN4U9TxMdg
/iQl3JuVPx7rOe9wb+eHSBNonOTedG47rryKprVLrqqSv4WBz2nCoTnO2LzsSg0zQ66SknsponiqqFx3XkmIdxiAncP0wD9lYa+x4zCu0IzG3cifIUbwti
d+KsQ67l9vNCa42PVh89i1UiaC0l1EoSrQjE5VoGWhJCi72npWyh+FKe6JnkCt21yKaFLlrg25mfOc7czeb8f9ZIg/TSSSu5MiTHpNkxcBampHiTI2Q+Ji
XeRFJNCMPxs5moadwww07mpjI98FnToN9zatREwrFPMybHnFHOCGf4kYZxhm4zZJuBm/Xrqi83F4825E73rc1ksqoeJ2N3dCg1WlW81mofkO3U9kzsllS6
bv0eXQIXVWesVDqVGh3Bo8+pwji9K7telVrPruqkbIHmSa1ZMDSNHDCH2cMPZs7/m39N01Pw7FLzyRf1nLNLGglhxJ9bdh/Fo4RYJk0YG8lYsS5qjBtj8p
k2RjHy2StSn8z8uB2WcAVGIwslfJOGD9CbXjQjAJroz0EMTbGFmNWCA6aNplJAdxqKRvPdyFH7BPKDrpRL5iEmS0BVPFoSpJii6CIP/0tBJSgFhcB+Z0XR
CA0dPQ+eIkSLkyJNhiy5WmpjgMHyjDZOgXmKlCjjsEeFg46pdFmtW25r8MxLb33w1V+RRTkqUJd7gVmLKrqENuusR6Ld9ljDWhBbRnfRAT+NIuDYRRn2VU
AZMB431bj/YAVQs08a3Y7p6FGxUp6U0dWJSBTEkf7Ik+Gd0+c/GxCB/q7zEvDerUL+zM513PFEB4BEfxe8CHguAO5/86WBKrAv1dnHHQDb31YK4juA+uRF
DpxODq872tHmnFyMfPVrKZkQF/CqR6wQAgH85/HvMAgK4U1HjEKQkgACCAji3WsHBJDFYQESkGqorPQx99fDkyUSMQOXiZNvhz9jW8tWqu9h/662Y7u6ut
UfNCWjfI6A10hNbzM1NThmTpkL5pq5bR5mCuab+Wnzi8wGs8nsbfY3R5l5c6rRYG7iVZRLix2/NzcFpwvHcyjPthbd714P+mflHSUvB+rJu2ZMbzVlG3Sa
HjNups0ts/hY7oVmvdm40ZHmOC7mJl7xGy7tD3Ng80bsf7Gri5/c1uSa9/jbAvz475nPxGduyz/bHuXijz6OPhrvw3E4BJ4IvDYFNID4UZPNd2rsJNhlZY
8fV4v8lSY8IvU9uEg0LkHEML9o+TwLzZdU0Mmaw08VZzdwJRiVvKrk7Ez+WoewyaDL5qcrrw7JuymF6xcywKD3UFUdVXevq5OCIwfdl3TWE5COKbjAf34q
rK3arsytOREi1pJn7T2dDG92p6Pd7cZc8XanetijMWiqvkPbig+627EpE5qIcR4RMQkahaHRiJkXbz4E8ez4NdZUW+2011qr5rUx3gQTTVIatp22W2ud3b
Yot8chVU6o5nRPvfvulOqjv/30jx++x8KPyGfOK2ONHchJ/9RgavtMa7/pmXGxldQuHf2H5f/s1L8dU00YN8342RfP6Kgm7ursN7Y/HWwb1noKGyltorKZ
2gYWpwWrYXVOiPNCXRDmou4BeFoK0CtF6N2fEeGZFXgWK/3U37DE4rmQD0F9mHiYoyJO+5Ijx8HBd5rXSy7HocUxiz7nTV61HRs2kychpkBXY+h2MEEjCk
o0BEgJUj6ek9ypSTdtfLDpNr0Hk4aiORp05jSN0kTNm0yiUaWjjdpRdXy6QdMC3PmT2NOKXvaaUWsuUh9yEQJavnSyngZEbQC1k10aUnKA4g2pZQDz1FBg
dWb1yIzxmafKEFv75GfeCxpOl2VW0kI3vu3SUoFcYqKruy2QfBPSeLoLdShK1EL0QiQxIFTCRjZrShlSzNkixjUP3V4G6ePEgbpGUpy9feQA/V5tgY6NiK
NoLt8aqScTfFhoz+00G4QhNiSusYezsiahMwsk82wrWL/t84YXagy51ngL3xcVKOp9n1/6Pw4nUvWa5iRfkRgTwk/EmWM6V3FsSJhpbeOz2PGSKXDwVvHW
7KUAb0wFa6cOz9qw3MGJl7BYlEtONxs3m1WGuJYeIpsNm5JLJ92d1aDf1eKUhaTeGEdHpsYnal8ImXmcZ86mBOoBWW6csJYpihIR+JiFIZ6Dxpi71JssO8
Et4FZoFUoQCTBSdMi6eCXGMtaYg1UuECPNfPeb6Pn/FBxVlU7t7mXz2QulzkmCYtU8crnYlPCs21+hlPwTGseSzcqlx3wJjlW91ICnHHSpMdyCJ9wkN04y
Oe3ltSMrDYgcShhbwAxPl5p+VGBiP59eHcSSYnmZcIe0+ZVI2gUQvPfSu20Zezj2L7EsWLnqSBFXtnCADd2HVkVVDSBzvkifZKMPG2K1Qw+yQFWlUi5VT6
pvbfZZPQfnUnrLYdWmUGczmN5fWHqKpPQcpQT3lGgT3CE+ODL/pite/YJyz6uUomHDntiLdupPyaqdW1jMgZN2Mr+mdhV1p0xODguHf9yQm2oqWT3Xlgf8
TAZFBjnXHrOCEAuThQh41m3sZafvnx00TuEjrG2nFyA6mneTIe+lIo6KBQlCWzVZl3AOguwVqo8Th855vSUfH0PfY/V9PyzMpCrISRMM2TMQgRPGW15HcO
UnY0o1jnKiXmE3VCq8RUZQmYk87UyCoCAhlc4bFzJKtrAX4jCy5c0MmOUJev6ubJsqI0eZ9ZhwZAe76j7/cuI+/Cnyc32JijkRRnwTJbmpbRqMjiqAxKwo
V/lpLTSiyZSXXSUec1kE0hNmCOgny2jI2sWgUySOREqXxnxtE61YOxcrEYeEkyzfHkkZnvbk0hHGkNnC+uPUzwfYgOWG9+nBRovzKHnMrMT9bVFjLWHRYs
LBMz42GsTcrHvwLIHZXcwe+YplosZJ1tTBiab5glSkjIzGOavgNqW0EXM5UJ7yC1YqXpJuQSl7bgJb+olEVzcAQ1KyIwPiBtk6y/o8XQpGP9fIV0YqyhmH
SZ7wTaxbSLMCReDZy5qiWaqkEEHZeqSSd2ObjFI85K2vmdbedN1eQ67zaY9ewClEN2llayJPRTHEJf5mNR/AQUc9SBDC06s+dWZdoRk6JHVKOIeNmIVpcC
G2zsl2Rih09jiupoLA0mogzrn91YrcyHw2Kp5pLknaTat7a0RoLA90ymkYgSY06tWY61VbjXmxiMjWKm7vBGYrZ0SCErAQs2BFkzaCluetd5a6IZa1+qil
FaxO+3L8GdaB3YRT9btZLGhwH9sDLrTtJQ8qoUOxBy916vRN/iH7aCnGBiALPXGdIcOAUiUfVO1ZaMzTx4vKRPoKUbgtI2cRd2MVlM8S8YBQMOJev8atiT
pt1j1f+7lDPQXNxD6IRyCJ8cjIUKRn3kbCLIQm9rdjO0c+Dl6oUYXXhTdyI9Sw+lL8KNEsEszdyw5ohWiCFSjrrHc/Hf3FFI2Wxpnl0NqVM5/f8d3kR7ri
zm/mhzzIz5fCm4z271ky4bnaT551UaVmFsza6jdqGCi1OSGt0AhNEYx+/f0HU/NxNIY/qr2c/z4tmPwCpfRXyWqZV383KZaz3xRVm+YnNuFZDswQeEiWIT
cQrl52mJnv3Ch/AcljReVZl7M3E9t2IzGRDOTM30SK+6v/Xu7EHvnFO2vrrqUg1DkRbGVrkYKGvIlnNs4pLYMltK3MBsxaE/YpsePRkBwJyURtFFgwIsQp
7ZSfq3A7tZDj0Ca17E7nXPzuvn7e06v7+3hvj482Nn4WnDkRs0F8qhnPmIyb9oYkSWysgVKT0qmFJrShNoGyMplpsMZnpjBKVe3pkm4ynqSE346F5bv/c0
ysqGq+sPqOYIsgbbwRs7Esx94QsJ4iDbIC5Yu+UN1dWr7hd29H5xn2xnzD907YUaRnrNg5EYh59aZMd7xakXSSvPLe4zSObBybi+Eie4iGaO0KlDsYAqRB
s392UrRucTqu2jbyfGpxkpTgenxNcYr1IQdrBfNMKz4jv5bwtozybES1LyDpRtC0FNntob2BUk01bGNsiAK93IsmWBxrhHUSAXwEPLBkJr4lGs3a/q6aUu
6zbKt8ggj70L5OkHXR/O2r/FvGPXrJVtyPP+1Xj8EPS++hP+6zKZZkArXF/vej55ONgSkkv8ddAM3uFd1Lf0IUNIeF7HtlD46lIGg1VdKhT40ojpSY5/EH
CuI7q7qTJ1XWF6qxSMDywKEDdZJShFnLtTyreXul8jk4gu62gtbphTSUxPuIYnKDph3/Plj4AKUiOujCQJygHezBzywaPQmvZsbqhf1KRGfYON8V1CN47/
/D5HkBUf+frFDxPl7yMNUWu5OU6EIXpn7rJGPjyvygHGeDUPrH1GQ4a9lEhiCnM/6/rE/5IvN7EtS0UApACQDTYp7JsU/mqdpltEBe7MK497uvZtHHQjZN
/PZLqtyXkCSY2TkpfjD94JbzH4az0MSJtd2bL9D7bA7J+xtlIWzouQqu7N2Nmp7pU99aaAtG6fdj+fQe2DgKEWvCbIVWd22axtqlSs/kGwrRNr9C9V+JV/
WV8M7NXtsIMCdCzMkzsPmsLjk52pxpvlO5QP/U8IcOFYk1lQJhfp1g52aE+mml7PC+ti9rSLGGclxfcmAQouigsNOzWv5Iq4f2t2MNGyhVgmjh3uG4Xj+i
rauznWMleyIZ9lMvMBXjjI2yOdO37xnD+3q00TOnBK/InNEEoo6pMru7tD+Zi5ta/z4rrqVGo/jU1HRnKfma1icr1drsV5pEy7OUZE7Pgo6s/f9N4Sfg0R
Ppf03T7G7ws44+ToWhZr/ttigjALgqK5ejbYrlU52qCWWO8o/AH0N2RsVymjFevn+bVMUsnWZlN+tiO0+xMU3Zpqiikby8fRnYHbwiv7c60VD+rLxtbnUO
KB+gmh4/4Jh29dlV0AiU5fBj97m8U0kheLHQj7htK1mxNoDVcViYdP4F76Tvs331BYeDsOg4kTsNNrfFM8keFYYJyEgSQYHtNp3L9mNnGF+/jTAdxuYzl3
C9RfEz2zO2aGGQ3FBC6j5s5mRm3Pv+k/HvJtNF2NR9bIJHtCZaWzsu6mJ35YofqMp4w29dFPDWBwd4L28dbsp6U/HM/cyA75t3A2TMiL6yHCjLNYGyXMMF
XF+dqjvy7Ejn3OrpPeTi6vAM/xmfDmxrdO44XjjF+PBthGl/7lLWkmdvUdzYNv72PcjQQGyyCU40mRH/bqAv/v1UZo6gNyD4WOKNBnnI2Zku3b0NbBo0Y8
diNbebOzJ2BOjtlHi1WkOfKn1+ytAMSBWKIsJTRKl71Xc/VfgCmIn/W/uyymKLUd4lU6T0606mf2zDfycXlaKVCqyqH06euG72ewnb4Lc6Ve85ddvPQt7v
KzFrMakfdzpvUmfWuq/08fZCiBQoyzW+2kBKFVsU24lQKNmqB9Z8IP/dji8vdb+8O5Br1WTVq0vRBRjFVoU2hXK7r/3eWRnZO254in3b93MMVGgap5Xanb
W37pfIenHNguB7JOiUR6aZMl99XqXJeh3YonQuO46N2AjNdvmSw5j321ct5DA6/znjooj3vv/khiiQkTmREfd+oD/unfUYGNx1OT/ku7Y+RHY9t4h641Jy
RRi/3n+CR2FeWAx/U2SLb/bCTr7LS39WVS16+iFv8PATMleMd8vy83PLyMdG/9wAM1+/1k2HCf72ACeWcOHNN5RR+Pc6Pf1BVZXo3ofDg1VP47l5Lu4JZI
p7shixPXgRvO59yd2gU/fUr/jq28p1qiq+tJgjdvTAEkcfDgqO8RE5UKB9FhetF+faiyqvfOe3dnxJKJlTyFJUD2uMzaCL7FABrkiSn9B6utyUCm1BZ0d5
VYcXFl/9NxEoO3xb7Vq9+U3zG/i289zWsoaNjtua50OptY3UmBhBu2Sh5zVvdzRuaJcBvLGjfP+2QpV9KQwr22kX2zmqxWt4F9tndFwOLu/eLzfUMt0NZZ
hMGc1oh1hsCzGe2T+lw9Dq3r1HS7p7J2PflMnM9hCrrSFGM6ZTUIYWdLfRbke53Raps77AcsvuRtSeWnM1o+z+f3aB4/5LoTdMoUjH0a0wPCLeNuoR+r1t
pBvfCn9+q5XJWdv5/aaR8FXfKocAC/8rVmct/B2Dpl/5gkC0SWSti/r9g17oCpMogjEXVWlOULrvZKJYiwaiXnNokb1XZgOSuJPBUbukELGxSuozixQ6+Y
pbUKSdjCi1awpR71bBnG5cPym8ITGMkCXyOrrfX5WjkbG10EzZ2YLEPIBCs81nlr7aGEUcEU97JPt17isO8Jcmf/jZrFHFpIhtdGb9hR6oWGTRjTnvLUT1
gqOhpg4oBxsbFN0Y3NJNGiJFNCRyqEUV/kP7Q7f4uKiFutSkURlMEcWjhJbJ96wWezHgLCMsynBjr26YuPo6pUBwHifONKBBcw54ZfKPuUbEnEdXHqEsSa
kjPgJzDy8Hnzhvqr/QAxmLjNbugRXZ5ZqUB43dmY+ypfmnuJYZgmVoWB7KJ8R5+5lfQFmuBNN09grJxUQW3C3MBBfH0yGLJQv3A1LZiJ7YWHhXKiuQmRrk
1pmQ4NadFkz3JqhJUwKqwl8qibrdX2oKFAaHCpS+VHeHdljnBNPzt/tv2A0cIJzx1bMOSecgengxiOPpnBAb8p5LB71aN+y20+iFuaxOW7AfWrRYkg4Zv5
gJFgvFUbkY7xBzTZgSUJZvfmqbMykkB7X7PiM12L07IcGtMy2IEZjKQnTFxiJ60tggXbd/o7IAMnxKrPixrjN6HF0F3tmvO7M9w57tWiXwYzLTKcgSWmac
Z22+F9MV/Ie59mcbvaD8knlvAIti35q/pbXEvpHMkrZ7h+F5O8scbihpGHshPTFjIP5CyVVsrnCP12OyARIde8g/ozZZ9LuuuRc92zVcvCjK/HZuPOv/xc
L8yDy0D8tZ+8JmeEPp/Ad2/VFGKsW9KT7OrT01kBmYxkK0R8e4NaXRQWVVdZ3ue6Bsj1XNWM2RlMFw9kTpNeWO5JS8aHw8wl0AytlKbKBWz1buyAhuOeWT
6XjfjIQiEkB6GOJg3bztJzOnc05AWa4ElOUXEv4bPv99FOx6Jb+SFm+5P9W1oL9FRuWUuHln1B81kBrqRiYWyTAB3I6A0L6cDaWF2MNhFGSIow3bY/rXAw
YvmubKtnfm+pzSaxP2D0XoTsSfHEqpLQc7exTNOzTY49iyWx4iCocfj44RlHBISFor64mNRpx4cOQYUAG/LmwPo9piT5srxUiPmsTTv0uJpun6KYR7x9G0
7cKmUWGrT/xiL2f/N6Glz2mI5ejSTL786alqShS4o/iedcBGN/+KV27ljqgNmC5VSAnjJJNcbbyQpG3TB9qMW1qyYg8fXaCV5J3zTBbvZL6BHYqkhNASia
62Xh707VPm7cZNDWlxGZ0rwaCRJBadXwmvLX8RUjwsTkvrizbcWqs5uNCSKzx/N7L8wpNmXnZKaHh5RlrGA5pbANyG4xqcJoqNFqeGW4MDf7JvZd1qV1eC
ubsgdvRBD1wfDNI4eOxkRz1Q24L8kyWw88J34pZCqVZm/6UA1bGqPV9tzgeBYjPTPTnWEY2JdoInMZsVna1O2B64F14tkRRzrZMcaxhUjomFZbgJg+pUk2
S1G1zTU2Lr3gwzjbNf1ktE70m0WzaJWwjT0dvHBhk6S+wdCWO74hEQvTZjvSZ3hT2JyWN/DyvT47sp7GkJN7tA4vjSYx2ddbZqwTUobn+bac92H5vtPvt6
9nVAMe+vdGA30gVutBQZHJ6ypfseM/fhH/T27rKjp07tOlZ2ZaRp75HntnRyhzmRb04kdtjSsXCQW+W28GYoRMsdc3crQS8qQq//wy0edn9PEk4vyfGBaZ
w8DGqg9Nk4kJsrRXOdWVtBZi/qvrr1w8TR/dfUXR8Cte/yLUBZvkV1fUwMBj+lZV7Lzcu8/kk4mH8/PywT7sbFYt3iMt3C8gHiVV4FXl9cjtcx29Xytizv
a7tM+GmhrNBbYEnHN2w7ENF+Ze10LcqqocF67+hLSDHx8lieyruq5ruBIgaygRPs0pYeERacHgyXcUJdm9JDQORtoJooAqqJ8HNv7JgVUJan6Xbm0BtPrw
IoQ67zu+aFbL3uMgOsqs4l1V16l8rULm9V2+r6W3dWt/MZo/NnMog8Y82gMxVpeokq9WlPnmbUZV1mi4d2iP7cv5WTGMfyj/WwPgwhQUMgRHRonINQN0J5
15lVHZNnJvA/HGsbG2S2BTUjjiMAZ38TL7viInM4Y+HVCndpJdaNRz7YE+jAN0EnHBeEvjl7JvTt8eQEdJwx0/4v7pIv9gbu8EWDsS7Gl69dTIPzF1Oue4
Iu6OjmaCl9Y6OM8WtsdGxzrJSxsVFC3xwdfR5ekkv4OniK8K0kLzyCaFs8NYj/WpoLLO/HvH9Sqq9rhPz8RXgHSmaV/iN6R6TY8VEEFDfRydMnEYFI9N2s
FN9bE9Q3rCblzOfQ3Ns6rtZWKKhqHnkOyqFtG/EV04rZW9yIQRk2JEqmMyEKg/OMKYaHFd0pIqc6ocPRHi6hsQ4EfIqNZ5AhBJJdPvk2rqbhcZLo4uFcab
9ITytmSzXbWxqaU3npRxKI07lvLn172iZ+sEdL+GRGh6HE2fsvUJYDHrRunV88o5ipZIlnJTngKJlEgpjOIBbmelNxYrvAb2a+m+wX+Qcr1GoakcHck8Tc
IvzZ+PrS9S+FoB0at0Ds6g3TuT1LOSS7u8wvqVhJKJ7aKlLRYeTEhMfWZHivtWuaopJDqmz8ChezMx5V1RW/+Vp8bMUvh0Qs9KcQ8rN8KAiuJcnvYAyc7F
mYQwYXzHvearx48eO1ec9HUAU99pMvmcwI9W+T8AK01QW7K8dFKeKzL2Jqql/E5J9NEVWNJ+9WZ2pLeNS20IzKyZ/8ztv0LFdcLJ7oyc/2oFBykJ4JRDw2
JgdO68XznN0j0GhEWJwjwTPOER6GRiMi4p1Bso5kJaF4ZluGGpSRHRcZW53h/bJDwyM5pNLWv0CenfFYIi199624ExJ33evY8ZreGSxkiw/4ojW3aJiP36
EYhK9nfjbZ3y+b5FXgT/HMz/QBjdCxH6M59I2NXMb3sbHRH2M5jI2NbPqP0dHnnPwM1NczZwUjIzmcgkzznj3DEy7IAHOP5I+gr7zmRoDlFqWHRgnmM1xb
kwK6TXgLWYAZJ/jmYhzJ8j1laaTYyOs2SWK6tmbOpoRy04skp2Beb4yjXL4ImPHZFZyN1Q3wNVcyaPlQFunybSIve4HX9WUu4OdnxrwgNCr9wKje9WxmvO
CLi3EUy3cQJilKA6FcwWyma2sSs8vExPTQC7DxAgCMztEnCakTKSxieWEKHaF69nKkMeoA3I/saUM0M8da2duGM+Od0RZn7fZijmL80uu829ixnJ5hdpqw
jxXSFIazTQ/gTsAeExww4UgknMWzI9DbibnFPhcFq5XIuxGVXl/InktYcOshxPTvPRD7vzPee4YE4vAhgZ5mweN0MMH/iH3XiNp63zX6EGANwOO/vQqvQg
ut6oKZPzAHg/lkuBMt2MrVPtTCLUgRu6kgcsfvsXIr5JzUs5k5goEoxKgP3iSMDE1d9mQF4vAs9oGlRhb9GH+9gKsjnWXl4sAq57kXysLTRviUp+BMOKUB
eCdBJbuPBYAL7ONoboqXj+gPYkscxcWnochGI9aKev6P3KWCOUDSpU/EWFur5Te4+PAoXi1/+IhSvNDRPauF8zn3wCVdoIq7eXMRKA8t3gR83S5bcJoBSW
5RNicMOnNvTQ04acJfyAPBSQGTSI7vmKUxrZH/FElluqeJHG52Uf0YzFNNUltwvLiP+7RF24g86ZhluK9J0UkQL38hod8kLcAtWTY8KvtQfWl+EC7gHBcb
pEXZgJPjp+E0Zv9T+NKhT4RPP3cgx15GZP/5OYf1fDkr5OvfocVr90n5b16JrIfS9z8IPNHAOeyeakz1albbTWhgC8su5oW/kFbzn8xl54QfwZ/W5Ey3O9
hhHLDeTIPRynLqxxOn/w/vP70lanyGDR0+w94xNbEz7Lx/4+5MUzJmXKXx0Nie+tzARIJjeTTPJTPR0Z+cQHTN9Q+wrYyngQtbGfIFTXCqzTe+kXmLIcPz
t+IHZI+2pZQYL4iMFsB/0JzHYb0DrJfFxdvKevsfs3Ny0Bi7t7HXewdupOyR9DnR4ZvZuYcX5tLT0+fTBQu52YKb8yKLvwpKFu4Ul6pFZS7cLii6veB5uq
yg9OZCcVHx05t7R6V37gCr6F0GKn+vy3MAg9IRoF638e7A7eYPZz9on3s//GEYQJ4/bGk3srLcvgxQCt84AGKfGKRCitsDaxmM2sAgRo3ZAoNqGLagQEbt
FoEGNv1U8LmA4BQvp1ZLBNqF6XrBkJdugapih4PdP5l2AL8NywrBaX8sbiL4VF2zfJTtPrIcAT7VU3X3RWHQ9+YO0vi2wiXrSmNJbgmAT+1b5Pbb4Kks2z
hHVTjeLe5ce3blmZv/vRdXXgCPgM9rn6Ml9z/dB14bc+uP1wFqluaIpXX1ONozHW26uo45YpnHeoDXxuSjx48+NqIBi4VBs0KWXjQGuhJU9z2ELsvCYEJY
d6aQUDDj9nDtIdIkYGltiaP5afUT6OxQLCIPSRhBnpmufoQ358yccXTAlCsUUoYqGIHeOe7eaI1CM0eCHyQEOJ0xV659IHgM5u6VgkDf0d3Bz+HIjE3267
3r+/efai89BXcrtpn96ApsUiuEN7ClYtfy9Fazv7oCWlQL6Q1oIrJHwOPj9llvg4z/Ykabb9Kab/NG0zd3fO+7t8MplL4ZO9p0m9Z0M3r0UwRKQdAbJJIH
t3cEy0UiRcPmFWVQ7+gI6hFqR5pQL7osFF66IdECovRjWbrw8p1t/UT6z4rcn4u7NGD+5vYkV7gjhX7Q6mJIk/6/lpaKezjjQPONMHlqOjkluj8gqUEz7P
qdJD9PZLQbMtrDA8mNdkd6cv1uX9dkxx3tYUanRDBWqKWiY2fa77+n7ezoUDRs+TrOC7UvC67RZTL6NYGgXEFBySfgOwNwunTx6W+J1Uk1SYlPfkPvSt/l
v0u068LbjLd6I9wpLtCPNOG0h7LbOOHs9nY2h9PGDm0P54S2tYWGjcO8LSy8YFZi87aEwZCiFezObgGiyxmlLuRkKjs8tsWGqUpW5WhO7FFyISO9ScFw9S
smel4JUU12weh8gzg0OsHP/pZQ/ZqYZC3zYFnaecHYK4StFPWzRPVAR3t7mgPYqCic5cfO5RfEzs/GFxYCzV+QT90W9BNZOKs0bx9YaiieSAjdvD7eRHYB
GG92Xd2lYi+wRCEtLKBaAnGzuIPt9VeeXtk1WaBeJfCmCyrritSvvAEEoq+Hhz8VYHo2S5cZXc8zBEulJQL588yuJ1scn3XZC/zeB1wtM0b84qVQ7lPLHb
7sQDYtDI+BteMsOVtycQbRbOc0FMYtNs6dANlBc6aWhLY/Gjs/cvWkacuKxS5/Co1JDfRCWR1Ce8JqtXJwhpGhjslIrHtsHBKnpDPnFWQU7RTDk01QlccG
vaAuKNMdu1BHX/7KOEXQSdLZtwd77TIwMRt1elCkvpw7djcLqNrnHmUrns6f1LOjOXmgyPY2NzNnKpqPz5QlmuwguPoJWGHOsd6qHf1Av1AY1YeMPgzxeq
QQZInB0+0PWQQ5kjgFHDTN8dABb2ukB8NS55Z3WNIx98joZiSDj8fGB9DVVAWagjASMTxp0B3UoJTll7a/S4MGtWOnlm/eGnrY2Xnq0c2bg8udrThssbgQ
W4rDY8sK8rFFQF/R2Xm6Sf1C1XBPDggt3Lsba0s6ZIOzh1kfsxoT9ORnl3WUcPcbMSLzuJHeFA10M6hQo1bYBoQqoOcciPowB6z9IRgWgWFKmHZoFytzP5
il936jMQUMLbLMxT8gB4WJc8f5B2M0NVgaQeFk3mgJoKQ0YGGFTyjn0Zq/N+9MOaaMoQ05g1p1WhHCh7t13BR14KAzEQ9H+Pi472wP7LKyq3zXwvztsupD
xkEHn2SsR7qfv19eBREcVXNINeAyUO35tSFzLRw2TYym8NUwUyNjBzypeSkaFw6j8Xg+BplKyjvZU10H9yHDXYhk+L4uuD3eJwCkkuo1imTe7X4yUKHGrn
OnxWBsLOhE13GNSs9odxQpotCVTiuGkyKRSC9ugsZRIhxGs8XQY+rcQ48gsAhbe093Z2eiu70N1g3BtX4Lg121tT0Hg10HORo0MdovSR07NdJ30Abnui/B
V/1GCg6LT8Qi00h036JyUqidcC+Piu0srgu5JOOweg8cR2439WG4ufr4wV09fQE+E94Ij1mqdq0GvasyFxnIWmy0aDykfdTiKEipDzC/irtgielDluANUj
G7j8BPWCf1eaeSvwNbsp3Atf+3ElQqzsCjpN8Sjb1gfjUwlfTdRwSUtJy8vBy3IifOsTMQbot/sVz+AijFHShktSwZv3pjrQIj+73RFQHEWiY5wKtGEhAV
Ux5AqAkgB3jWljO5xwkObAQZbsch4p3CXckIRzau+2m0hPmoBpytVhHArV7BjCpybnRiY2wqbqU9A8Q1Jv+vOj7QqP9UbvvfDVugK/x0Of9vVy2wurI2jB
gGB65oWXrtvWqpa7C0U6ZwmFsQCPPc22CpZ3gL2aCQElsAXJJtJ+/XTb10dRVbkVIas6Evit4Rp2Xdu9xrHacVDU3Xd+V4xdEi6IwXL06+gglp3YtR8S/A
spqdDp92nJXwjFT6fcgOXQCW8edWv+vK0sIS1q16717+NiDP3y56taR8HQnQp20/xsXTZ0TQ42gcL1f9dC40Pg3++Gzg7hDpr5XFVKRgV1frpZOTIMXmJC
Xj6Rvtxaq0bnICbH8PHOvr52Z2/AbA8o7fAJibrZfOzAB0jaO0zgJmYSGVTs+E5pvJ//39HuawSG4uPpByNtRZwiwtTN5qiJ+Yvw3cu5fyLflSvr4mAKfk
ba0tRR7ReK3kzv91/AQ/Vc7km8mab35uKKnF7QpiMXhPzplcGsfYkWjq3BKaphmBW/d4/ruPZVPj4ATFUWqU//TsmkcgDojFtjOlNTVXn1a3zeTkxGSddP
WFQ0pFTKn1vdIdXK1464nlCWuteCg3/Z7Ui0OLo0fcMCJRdl2f5MUFcAKIIihYcVa4sqWye91EDj2OhhYO9xXg/n6uLmqBu4KL/glO6TkKmgREYbA96j9k
IA3uFkhFeqgXgWgtAbTo5zs1bX35U1dq7ysHwM4/+72zcESBpyfR4t4+GTgv5jInFtkTPO1YSrB32uEuBHTpn3q8y3Ik2k1VTaTgA6boLZRrYPGYINuu1c
S0xS7Q+FkCTJEZBsL9KCFJlGxgdeXaEGLoRmW+9vpFbeCw9AbuT3Fx9SfD4XL9V6WeoyAQEnYNXILYdEgvHGyAN7ybHJVwQXtdrJ0i+E/qWc6PzKiO8kmC
P7aTCRy4/Iel194rjws9yHcPz9den9AGO3+okTPR+CT83ZloCWRyBpqQKF5CEhJ9xQ5YjL2drszBAYexs/9AArade1t7Zf3qlWDktYxft8RCuZffwNF3kj
M98IlYPJ6fiSKTM1AEPh5LSMzw8M11wKJt7bAoBwccys4Wh05dWIHh6k9ycvL3cYVTfGwshfQJLq1wV39s6bmPD6nfgGgA0KKnN53oydqby2pLCTy5OfG2
8JEzvVnvkZKQpS3Jl7ACPBTY6NZ9q/SRpZfePFxXf3GHTCGWmxEII+hJ4bsNHx5qVODFioCa/as5gk0NvQBZRjZD2TZEzIMO18pwjPLLynAwAeOFuCuxY0
OA7s6A/Yv7lx2UV6a4QLbl5uI3mwTyFgSY441KKD49zHnK6nxZVT0LmU16R0CSMZDFmhqZ4mRjYZp0/d9esb2L4Kz2d7Ph5ti54bxU72OhmWuO/p5WqtMq
ugSYAP1bQtX3f2FUE+FILZQZzjO9b4tHEPLg+aZ2OCGzqmEsOMA8GWuUm4QiQdzSLm4loups92N73ZkznrMc6WbDzbFzw3mJ33dBxFwozROrhitNdkRrIV
sZkDyvUI2PghCHo4/9nPR4itX3IFZRsnBnMHffzZq778YOqhyKWFIyohppz6pOU50YxySjM1jJ0NEsy1Jbl2WpLUfunEvimVX91urSyzh8Q8s5b60HcylN
M9tBrK4Zx6oxYKEc1pTGyTZwZjpumvs3t4wwSKzz23/Y3k/Oyr+bDTfHzg3n4bPYi/PG/zCqDJgtpstgMSgogWWSp2NRTSy4bhJqDrSyaWUA5shoEzrIaE
ahjFsJwrJxquf5uHYwmDeZOR9Yk49JTwo42fRuknBTOM1nndq+MvHgQbku3ELBFQdSYMINzFsJy8W8S/WoEaw6pBu+dVWAOgBFK95glMSqroCFOOb1Y01y
rc6tzIgaKRkGzrwEt6WsF4qzMq/XAZghDtNrYyBYMFFnmXJxHtdeO5CzTenmkJ37b4z/5TuV/JuvolhtcmwvwL2n+ZYaL5/x1i38l/UxdxPO/NPEArFSZa
WMdkUhzs8TwtSDVRGpBX0X55k+tGUyCLQwPWj6R5keB+0y7WgzBQtaWEOqE0KvjB74llMBAdN73JPAWTq62ezmDHLr1eYt8MWdueCEB6siQjRekT9rASPy
ALBF/kyIxovlpOMm/5Blda+J4KS9jbmlPlcvL+/XqgAsLHysWe6Wqf1PZ+f+nVWq0frZGL0Ia3T5d7B9CJRXz5EA+asepid9ewiyL2IzuPvWJG+j8UM+3v
ZQlX1UWRy+rC99kXzZkphGGAW1YX6qyZ+9cfs/sGnu+VRzjVdOsr/FerCgb6PRWd1DW2vTmS9ipw3+LlMNgo/F2IMGcJZBN9vNsXMvzsv2aWx0bvoPkduB
95qD61DXL3pEpjV1tlpH+vdBbB0HrAELBJzgCyvD8LFJmAWIrinJqul04OI1W70dJd7x+3wa2PPKA1Dci5tlJadPLlkVMSwYZI2eTXzoVKtrFdtJg5RyAH
BrfrRHAHDwknuYGwvwsFzw3p4wC1HP6ji6UaVfFTBNXJUU/8F+zH83OFb8phkc/rlju+GSNao43i+t1lR2TYoqVCMCnTmmjxGPTrArgnlM0qgePzO/BRVI
9vEulzNc7q9d01Nds+ma36oWNbTELSdk6+r9r8a5vu+bwLnI5q3W3fyP+ftdJmSvjXubR3g1m6lA5h8ELrfgBLfworTo30Aje5M1vSHr49vUxx1VIQ7jwP
uQ5ew//j9AV/l15/y5q/oZT7CaJ3WqgdO3mpBafHzy8fWf5qpy3T7ZuV5pqarWup2wajsZTkVQi9N3a6QCuf4HCqL5ebUAXMhFLETRLVWxGPC9br9DFrgW
6/ou1q+/i1kMpBpvu+1l1CeqLTHKfm0tg5lyqd8rhzzWAjxd7k5NTC0rOmtPZ7MSZ9vHy8tukENxLpD/W0Hfe38UtD/yPo+gmw0tF77bAg+nw80m4pHxEb
E2nx0H3mtWCSfehyq8LZ6QsRp2EqfwFpzGO7OGcWrxCeypPbPn9sJe2it7bW/srb2z9/Yh/3i8gJ6kx+s80o6nx5/Hour5MaF4Nvdzcj5WquJs37mDcLpR
h1C6R4/HU4CZisKeQsG91KcBDWlEY5rQlPu4n2aZ+UFm6d8Vvp/+W60lth7/2Vn4/+1Rn17b3ER8e/sFX2xK39RW0if/zDP6++bPnzx+6S+bvX9/cv72/q
KynzY3/+7od67hi++2X6qj7lAK3EscVDcCexb3Y7O0WNZypHPfd28vpTGz4k07/mW63PpqthXSLGpLM49HeN4n1Qj5FetDYswe1Ev6a1jWR/QoCBwWsYfF
GoGKQAoslHJMy86usdZtK0AR8AYPn5WTYTGieFbJlL+2qEyEenhGCHfIpqXrPJD5Ahe3WrStrB9AHOvpTTTE1QP18LudO7PWZsx1MkVF4LqzmBVitMuRAS
JHuuN7FMcHy57QHAiOmxKpZKjPmVkokcpeyJGz18/MUoIs7mpoaMqpkaKYuXZbsbDimQeFZccrq4UZqpmTa9YqCcmiwL2YXVAF1VjYelf3e1osO1vsrwV9
Hs9oHvseRfL4WON638lIAUKpkCUwi78P2IpXzYp2KVs2uYdyXzPcZ0rnX+ZFLbUgJHCOoV55X9UKYWChVGBq0mi+0EBNswiBugLKCISEIyatd6Ut9kSZx4
zCGZWg3Qbx2UhB41JZ50wPiqrXFjVA2Owu5yKJOP4mpdthqHzHV2+XC9rZRRcIAroCohFIEUiVqT56QGlVGAb6mqc8uvgERkux6tzMKLhITHruKKHSaQF9
bdUCxZrS7BwrsHpkb0qlAtEzdq8TQB4e0DVAu3BGrUtbZAzVP6+BqBoZYUlbcdVDEXyJHexr6DMY32Lqjo8TYzcRJin2erCLdNZDihJvqPJ6c3koNqD5OS
IDU8qu4zI4BmaMFqhkT33IUEWJoTRDKDOqLxlQbF0VLl3ykpREToUh+ve1tZvbhSiOjIKg0VmGLXMisydMejuspzObi698Z1dvZrEpc+kVmjI9WCDbDlos
OxshQdDn8RV1dnZO9dhyfWuoCG9bi+vbGUx95WujWANaBNVVYRjqa1R8IjS3oySK3Dbqiu1JNgdKMlRhjQeSyS2BUTGgvAqGlh1PLdET7Fa1eSjznVlVVI
Vh/74mRRWN9IKqNiisCiHE2kKLFIEtHTcC1dRfO7w+1hgYHbGHXa60Z22EJDbtQQvUQiKbIQI+vPN3vPf8hjyRur7EubBiSx0SDWivW+yWJF/e28UBE01g
ZX8F2FgvL0+uQgKwsq0A34b+ytkkBSEh1NNcAZfdYaM5bk+VVqEeg5ILO+qvymy9OgSWpAj642kV5ZxWtKorH1rs91XGCrh3n6ogcqq/HfJ/Ssqyyz3u3K
iur0eg5MoYjbrKLLQOGyWpVf0pqqIWotXnqqtX+s2Kr+sI3OlOBa5OaPW3WQM+VeEs+eLyzOFRwVcAA5ehGhLAmasUmxMkgG7XMQvxR0ejysxuFo0GWP8C
sHXucvQ3XB10u6W31zysB8IknKko2vOPEk+sBT2NJbeONuBxmWLPm/euLxOgFWzxpg5Z3Ax0lZb6n7SkaYctQqiaulooJMK55+x3riq6vhW4cGHvRl3VF9
qE99VXD11OUXW0EOM+11C9gsXsldJ1zLpTXV0F7k1oXWmzPLMu1/tjftkSi12OAl/2gNE8uMP5i/kylpC1uUDZCnIOOXOWMRJqevaMsOnmqU6R1F7licqV
3UKtw64A0+kb5waJnYHwaf2A0dPlwAZaxz/7Y/31KW2GoTbj9ncT2iJC3RlQfvWzeXhX98WuRWUPVXix2+fHvoZS/Zk4Tri3SwyYvB0fQyvCAsvR1XvR74
CLQw4eLbz0S73eH2DGrYgBuK9iAG2A4QLCCGJlviwqLj3EiRI72COfXQforV2uSSwnDnKeFTj+t643HHaY29/VFBkA/OSVzJdz++7Ju74eeAloIAYAAeD/
mXuPeflE/N+BPOBbJ8noqCDWaeB1R0Z/Dt72WKITNG70KzGLXNO4QdcKN/ry/ZeYDf2lsTSdxXUeLrp/SOiB32GTRWFIcXUjL907NQ6uEoNnuHUa0MecmZ
gLy7Z38X5Qo29YN3CpwQt3EDaYiPZSeanRuNqpOIgl+jzHF2+M3YZcCF+rJUMaPH0tU7+Ub3S/IOHXGjSR0PbS6RAxwFavlYdWbYn15C6p4MrFdQIG4JL7
9RHquS8hdAuI3A9oxfqqUi5bgy24yLbx00E5r1O9qv5cEFDXqCCdOr+AzhMxrsGU8xtNL67At6Gbaczf6fjX4lwo4P3q8XrREeav0jjPcomqZPfijzHfUK
nMhI5VXbOQ7zvkdnJVFzDo6tDdE7l0TzEtArv+k9t/E9/p4us1XjcQU61o3VBMQx2lwiSY0+gwulJJWiRGUprxXp4a3s3IZdGMdFsV4au5NrbDgkCi49AD
o9AB/e5WguNQMD3+tzQMpBlAz9V9BWWd3sUqCMUekf+5CL5w2Z7QulUe7IT5S4x+troZvf5LQVOD5fncjyx1p35E2wWVBcAGQKnCJ3JMButhe4vbZe3Uhq
UUm7RlorTCslthvHbbslKmTe/sRVPg6jqOajShsJM6VCiKHqEfsAJ3YQIuu8cBs9Ojrf1QeNTmgPaIV/mr7RQT3U/EpOjrmnBpGyBqwxDtNUKMI7VO9Lot
qCRi8qj4dkx0GxMR3Xtys+CZ5vzyB0rbidYs+bftEtpuL3IVkshP1eR1UAeSmqnseEsIu11qwHUzvMu/svGd3+jtcGLQNnX4Iu/qx72trV6FNrWQX6nAW6
3NmZxCyT73ALcBPgT4AOBTgC+nlbxUAkglgAIgaADMLgsHXrRwjLBgbwlgCbBxoMra+EMBfIWDc8vPdvddrUMRmqtBEwChDeBNgHsA9wKeDvg24FP1PLRH
k7kDahV+AfgyANfkz8UKwAcrfrkV82tVxcVfOUlUWHI76ilqfFIL+FQrYgcCIBmCqQCfMkDwTWsycgh46GprSlIAbw6b9ysgYBD/FWKgEaJfIQ5aTI5IgH
N9KyTBbnyW8oqpkyGCA07TCjbbOK0QaxeDFeKogTNZYlRgLClfcnC/JAnCJfIiFI6PJ5ItB8mE/HZpIKpuhNaeMxMXDVeCjpGUY1ECcHnJY8QS8pJIiEsA
hoorRiq+cALM7ZKm4EmSyIgDKzZs2EKIwSME4/QdaXUWySLQKqoKo/bwvi8hUNH4okHkMpPGd60928ZKkiyDYNSoEbv+zKky+gBcQ15GufQkcZ0WadTRUi
0aK2kOUSMHAlBYctcIZ82aWWwkHsFK5HI0ayNLUGZNJTjuIEXw7Y3tn3NK8y/GZvEnqxIA"""),
("IBM Plex Mono", 500, """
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"""),
)

_LOGO_NUIT = """
PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAzNzYgMTUwIiB3aWR0aD0iMzc2IiBoZWlnaHQ9IjE1MCI+PH
JlY3Qgd2lkdGg9IjM3NiIgaGVpZ2h0PSIxNTAiIHJ4PSIwIiBmaWxsPSIjMTAyODNBIi8+PGc+PGNpcmNsZSBjeD0iNjAiIGN5PSIxNiIgcj0iOCIgZmls
bD0iI0M4NDUyQSIvPjxwb2x5Z29uIHBvaW50cz0iNTIsMjggNjgsMjggNzAsNDYgNTAsNDYiIGZpbGw9IiNDODQ1MkEiLz48cG9seWdvbiBwb2ludHM9Ij
UwLDUwIDcwLDUwIDc2LDEwMCA0NCwxMDAiIGZpbGw9IiNGM0Y1RjQiLz48cGF0aCBkPSJNMjIgMTA4IHE5IC02IDE5IDAgdDE5IDAgdDE5IDAgdDE5IDAi
IGZpbGw9Im5vbmUiIHN0cm9rZT0iI0YzRjVGNCIgc3Ryb2tlLXdpZHRoPSI0IiBzdHJva2UtbGluZWNhcD0icm91bmQiLz48L2c+PHBhdGggZD0iTTE1MS
42OCA4OC4wIDE2Ny44MDggMjkuMTk5OTk5OTk5OTk5OTk2SDE4NS4zNjRMMjAxLjQ5MjAwMDAwMDAwMDAyIDg4LjBIMTkxLjA3NkwxODcuNTQ4IDc0LjU2
SDE2NS42MjRMMTYyLjA5NiA4OC4wWk0xNjcuOTc2IDY1LjMySDE4NS4xOTZMMTc3LjMgMzUuNUgxNzUuODcyWk0yMDkuMzA0IDg4LjBWNDYuNTA0SDIxOC
43OTZWNTEuMTIzOTk5OTk5OTk5OTk1SDIyMC4yMjRRMjIxLjMxNiA0OS4wMjQgMjIzLjg3OCA0Ny4zODU5OTk5OTk5OTk5OTZRMjI2LjQ0IDQ1Ljc0OCAy
MzAuNzI0IDQ1Ljc0OFEyMzUuMjYgNDUuNzQ4IDIzOC4wMzE5OTk5OTk5OTk5OCA0Ny41OTZRMjQwLjgwNCA0OS40NDM5OTk5OTk5OTk5OTYgMjQyLjIzMi
A1Mi4zSDI0My41NzZRMjQ1LjAwNCA0OS40NDM5OTk5OTk5OTk5OTYgMjQ3LjY5MiA0Ny41OTZRMjUwLjM4IDQ1Ljc0OCAyNTUuMzM2IDQ1Ljc0OFEyNTku
MiA0NS43NDggMjYyLjM1IDQ3LjQyOFEyNjUuNSA0OS4xMDggMjY3LjM5IDUyLjM4NFEyNjkuMjggNTUuNjYgMjY5LjI4IDYwLjUzMlY4OC4wSDI1OS42Ml
Y2MS4yMDM5OTk5OTk5OTk5OVEyNTkuNjIgNTcuNTkyIDI1Ny42ODggNTUuNzAyUTI1NS43NTYgNTMuODEyIDI1Mi4zMTIgNTMuODEyUTI0OC41MzE5OTk5
OTk5OTk5OCA1My44MTIgMjQ2LjMwNTk5OTk5OTk5OTk4IDU2LjI5UTI0NC4wNzk5OTk5OTk5OTk5OCA1OC43NjggMjQ0LjA3OTk5OTk5OTk5OTk4IDYzLj
M4OFY4OC4wSDIzNC41MDRWNjEuMjAzOTk5OTk5OTk5OTlRMjM0LjUwNCA1Ny41OTIgMjMyLjU3MiA1NS43MDJRMjMwLjY0IDUzLjgxMiAyMjcuMTk2IDUz
LjgxMlEyMjMuMzMyIDUzLjgxMiAyMjEuMTQ4IDU2LjI5UTIxOC45NjQgNTguNzY4IDIxOC45NjQgNjMuMzg4Vjg4LjBaTTMwMC4xMDggODkuMTc2UTI5My
44OTIgODkuMTc2IDI4OS4xNDYgODYuNTNRMjg0LjQwMDAwMDAwMDAwMDAzIDgzLjg4NCAyODEuNzU0IDc5LjA1NFEyNzkuMTA4IDc0LjIyNCAyNzkuMTA4
IDY3Ljc1NlY2Ni43NDc5OTk5OTk5OTk5OVEyNzkuMTA4IDYwLjE5NiAyODEuNzEyIDU1LjQwOFEyODQuMzE2MDAwMDAwMDAwMDMgNTAuNjIgMjg5LjAyMD
AwMDAwMDAwMDA0IDQ3Ljk3NFEyOTMuNzI0MDAwMDAwMDAwMDUgNDUuMzI3OTk5OTk5OTk5OTk2IDI5OS44NTYgNDUuMzI3OTk5OTk5OTk5OTk2UTMwNS45
MDQgNDUuMzI3OTk5OTk5OTk5OTk2IDMxMC40NCA0Ny45NzRRMzE0Ljk3NiA1MC42MiAzMTcuNDk2IDU1LjQwOFEzMjAuMDE2IDYwLjE5NiAzMjAuMDE2ID
Y2LjU4VjcwLjAyNEgyODguODUyMDAwMDAwMDAwMDNRMjg5LjAyMDAwMDAwMDAwMDA0IDc0Ljg5NiAyOTIuMjk2MDAwMDAwMDAwMDUgNzcuODM2UTI5NS41
NzIgODAuNzc2IDMwMC4zNiA4MC43NzZRMzA1LjA2NCA4MC43NzYgMzA3LjMzMiA3OC43MTc5OTk5OTk5OTk5OVEzMDkuNiA3Ni42NiAzMTAuNzc2IDc0Lj
A1NkwzMTguNzU2MDAwMDAwMDAwMDMgNzguMTcyUTMxNy41ODAwMDAwMDAwMDAwNCA4MC40NCAzMTUuMzU0MDAwMDAwMDAwMDQgODMuMDAyUTMxMy4xMjgw
MDAwMDAwMDAwNCA4NS41NjQgMzA5LjQzMiA4Ny4zN1EzMDUuNzM2MDAwMDAwMDAwMDUgODkuMTc2IDMwMC4xMDggODkuMTc2Wk0yODguOTM2MDAwMDAwMD
AwMDQgNjIuNzE1OTk5OTk5OTk5OTk0SDMxMC4xODgwMDAwMDAwMDAwNVEzMDkuODUyMDAwMDAwMDAwMDMgNTguNTk5OTk5OTk5OTk5OTk0IDMwNy4wMzgg
NTYuMTYzOTk5OTk5OTk5OTk0UTMwNC4yMjQwMDAwMDAwMDAwNSA1My43Mjc5OTk5OTk5OTk5OTQgMjk5Ljc3MjAwMDAwMDAwMDA1IDUzLjcyNzk5OTk5OT
k5OTk5NFEyOTUuMTUyMDAwMDAwMDAwMDQgNTMuNzI3OTk5OTk5OTk5OTk0IDI5Mi4zOCA1Ni4xNjM5OTk5OTk5OTk5OTRRMjg5LjYwOCA1OC41OTk5OTk5
OTk5OTk5OTQgMjg4LjkzNjAwMDAwMDAwMDA0IDYyLjcxNTk5OTk5OTk5OTk5NFpNMzI5LjkyODAwMDAwMDAwMDA1IDg4LjBWNDYuNTA0SDMzOS40MjAwMD
AwMDAwMDAxVjUxLjI5MTk5OTk5OTk5OTk5NEgzNDAuODQ4MDAwMDAwMDAwMDdRMzQxLjc3MjAwMDAwMDAwMDA1IDQ4LjY4Nzk5OTk5OTk5OTk5NSAzNDMu
OTU2IDQ3LjUxMlEzNDYuMTQwMDAwMDAwMDAwMDQgNDYuMzM2IDM0OS4xNjQwMDAwMDAwMDAwNCA0Ni4zMzZIMzU0LjIwNDAwMDAwMDAwMDA2VjU0LjkwMz
k5OTk5OTk5OTk5NkgzNDguOTk2MDAwMDAwMDAwMDRRMzQ0Ljc5NjAwMDAwMDAwMDA1IDU0LjkwMzk5OTk5OTk5OTk5NiAzNDIuMTkyMDAwMDAwMDAwMDYg
NTcuMTI5OTk5OTk5OTk5OTk1UTMzOS41ODgwMDAwMDAwMDAxIDU5LjM1NTk5OTk5OTk5OTk5NSAzMzkuNTg4MDAwMDAwMDAwMSA2My45NzZWODguMFoiIG
ZpbGw9IiNGM0Y1RjQiLz48cGF0aCBkPSJNMjA5LjQzIDE0MC4wIDIwNy4zMyAxMTAuNjg0SDIxMS40NDZMMjEyLjQ5NiAxMjcuNzM2TDIxMi45NTggMTM1
LjI1NEgyMTMuMjk0TDIxNi42MTIgMTE3Ljc4MkgyMjEuMjc0TDIyNC41OTIgMTM1LjI1NEgyMjQuOTI4TDIyNS4zOSAxMjcuNzM2TDIyNi40ODIgMTEwLj
Y4NEgyMzAuNDNMMjI4LjMzIDE0MC4wSDIyMi4wM0wyMTkuMDQ4IDEyMy4wMzJIMjE4LjcxMkwyMTUuNzMgMTQwLjBaTTI0NC4zMzIgMTQwLjBWMTEwLjY4
NEgyNjIuNjg2VjExNC42MzJIMjQ5LjAzNlYxMjMuMTU4SDI2Mi4xODJWMTI3LjEwNkgyNDkuMDM2VjEzNi4wNTJIMjYyLjY4NlYxNDAuMFpNMjc4LjY0Ni
AxMTAuNjg0SDI4OC43NjgwMDAwMDAwMDAwM1EyOTIuNzU4MDAwMDAwMDAwMDQgMTEwLjY4NCAyOTQuOTYzIDExMi43NDE5OTk5OTk5OTk5OVEyOTcuMTY4
IDExNC44IDI5Ny4xNjggMTE4LjM3UTI5Ny4xNjggMTIwLjkzMiAyOTUuOTA4IDEyMi40NDRRMjk0LjY0OCAxMjMuOTU2IDI5Mi41MDYwMDAwMDAwMDAwMy
AxMjQuNTg2VjEyNC43OTU5OTk5OTk5OTk5OVEyOTUuMDY4MDAwMDAwMDAwMDQgMTI1LjM4NCAyOTYuNjIyMDAwMDAwMDAwMDcgMTI3LjA0M1EyOTguMTc2
MDAwMDAwMDAwMDQgMTI4LjcwMiAyOTguMTc2MDAwMDAwMDAwMDQgMTMxLjcyNlEyOTguMTc2MDAwMDAwMDAwMDQgMTMzLjUzMiAyOTcuNTg4IDEzNS4wND
RRMjk3LjAgMTM2LjU1NiAyOTUuOTA4IDEzNy42NjlRMjk0LjgxNjAwMDAwMDAwMDAzIDEzOC43ODIgMjkzLjI4MyAxMzkuMzkxMDAwMDAwMDAwMDJRMjkx
Ljc1IDE0MC4wIDI4OS45MDIwMDAwMDAwMDAwNCAxNDAuMEgyNzguNjQ2Wk0yODguNDc0MDAwMDAwMDAwMDUgMTM2LjM4OFEyOTAuODI2IDEzNi4zODggMj
kyLjA4NiAxMzUuNDIyUTI5My4zNDYgMTM0LjQ1NiAyOTMuMzQ2IDEzMi4zMTRWMTMwLjgwMlEyOTMuMzQ2IDEyOC42NiAyOTIuMDg2IDEyNy42OTM5OTk5
OTk5OTk5OVEyOTAuODI2IDEyNi43MjggMjg4LjQ3NDAwMDAwMDAwMDA1IDEyNi43MjhIMjgzLjI2NlYxMzYuMzg4Wk0yODcuODAyIDEyMy4yODM5OTk5OT
k5OTk5OVEyOTAuMDI4IDEyMy4yODM5OTk5OTk5OTk5OSAyOTEuMTgzIDEyMi40MjNRMjkyLjMzOCAxMjEuNTYyIDI5Mi4zMzggMTE5LjU0NTk5OTk5OTk5
OTk5VjExOC4wMzM5OTk5OTk5OTk5OVEyOTIuMzM4IDExNi4wMTggMjkxLjE4MyAxMTUuMTU3UTI5MC4wMjggMTE0LjI5NTk5OTk5OTk5OTk5IDI4Ny44MD
IgMTE0LjI5NTk5OTk5OTk5OTk5SDI4My4yNjZWMTIzLjI4Mzk5OTk5OTk5OTk5WiIgZmlsbD0iI0RDRTNFOCIvPjwvc3ZnPgo="""
_LOGO_JOUR = """
PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAzNzYgMTUwIiB3aWR0aD0iMzc2IiBoZWlnaHQ9IjE1MCI+PG
c+PGNpcmNsZSBjeD0iNjAiIGN5PSIxNiIgcj0iOCIgZmlsbD0iI0M4NDUyQSIvPjxwb2x5Z29uIHBvaW50cz0iNTIsMjggNjgsMjggNzAsNDYgNTAsNDYi
IGZpbGw9IiNDODQ1MkEiLz48cG9seWdvbiBwb2ludHM9IjUwLDUwIDcwLDUwIDc2LDEwMCA0NCwxMDAiIGZpbGw9IiMxMDI4M0EiLz48cGF0aCBkPSJNMj
IgMTA4IHE5IC02IDE5IDAgdDE5IDAgdDE5IDAgdDE5IDAiIGZpbGw9Im5vbmUiIHN0cm9rZT0iIzEwMjgzQSIgc3Ryb2tlLXdpZHRoPSI0IiBzdHJva2Ut
bGluZWNhcD0icm91bmQiLz48L2c+PHBhdGggZD0iTTE1MS42OCA4OC4wIDE2Ny44MDggMjkuMTk5OTk5OTk5OTk5OTk2SDE4NS4zNjRMMjAxLjQ5MjAwMD
AwMDAwMDAyIDg4LjBIMTkxLjA3NkwxODcuNTQ4IDc0LjU2SDE2NS42MjRMMTYyLjA5NiA4OC4wWk0xNjcuOTc2IDY1LjMySDE4NS4xOTZMMTc3LjMgMzUu
NUgxNzUuODcyWk0yMDkuMzA0IDg4LjBWNDYuNTA0SDIxOC43OTZWNTEuMTIzOTk5OTk5OTk5OTk1SDIyMC4yMjRRMjIxLjMxNiA0OS4wMjQgMjIzLjg3OC
A0Ny4zODU5OTk5OTk5OTk5OTZRMjI2LjQ0IDQ1Ljc0OCAyMzAuNzI0IDQ1Ljc0OFEyMzUuMjYgNDUuNzQ4IDIzOC4wMzE5OTk5OTk5OTk5OCA0Ny41OTZR
MjQwLjgwNCA0OS40NDM5OTk5OTk5OTk5OTYgMjQyLjIzMiA1Mi4zSDI0My41NzZRMjQ1LjAwNCA0OS40NDM5OTk5OTk5OTk5OTYgMjQ3LjY5MiA0Ny41OT
ZRMjUwLjM4IDQ1Ljc0OCAyNTUuMzM2IDQ1Ljc0OFEyNTkuMiA0NS43NDggMjYyLjM1IDQ3LjQyOFEyNjUuNSA0OS4xMDggMjY3LjM5IDUyLjM4NFEyNjku
MjggNTUuNjYgMjY5LjI4IDYwLjUzMlY4OC4wSDI1OS42MlY2MS4yMDM5OTk5OTk5OTk5OVEyNTkuNjIgNTcuNTkyIDI1Ny42ODggNTUuNzAyUTI1NS43NT
YgNTMuODEyIDI1Mi4zMTIgNTMuODEyUTI0OC41MzE5OTk5OTk5OTk5OCA1My44MTIgMjQ2LjMwNTk5OTk5OTk5OTk4IDU2LjI5UTI0NC4wNzk5OTk5OTk5
OTk5OCA1OC43NjggMjQ0LjA3OTk5OTk5OTk5OTk4IDYzLjM4OFY4OC4wSDIzNC41MDRWNjEuMjAzOTk5OTk5OTk5OTlRMjM0LjUwNCA1Ny41OTIgMjMyLj
U3MiA1NS43MDJRMjMwLjY0IDUzLjgxMiAyMjcuMTk2IDUzLjgxMlEyMjMuMzMyIDUzLjgxMiAyMjEuMTQ4IDU2LjI5UTIxOC45NjQgNTguNzY4IDIxOC45
NjQgNjMuMzg4Vjg4LjBaTTMwMC4xMDggODkuMTc2UTI5My44OTIgODkuMTc2IDI4OS4xNDYgODYuNTNRMjg0LjQwMDAwMDAwMDAwMDAzIDgzLjg4NCAyOD
EuNzU0IDc5LjA1NFEyNzkuMTA4IDc0LjIyNCAyNzkuMTA4IDY3Ljc1NlY2Ni43NDc5OTk5OTk5OTk5OVEyNzkuMTA4IDYwLjE5NiAyODEuNzEyIDU1LjQw
OFEyODQuMzE2MDAwMDAwMDAwMDMgNTAuNjIgMjg5LjAyMDAwMDAwMDAwMDA0IDQ3Ljk3NFEyOTMuNzI0MDAwMDAwMDAwMDUgNDUuMzI3OTk5OTk5OTk5OT
k2IDI5OS44NTYgNDUuMzI3OTk5OTk5OTk5OTk2UTMwNS45MDQgNDUuMzI3OTk5OTk5OTk5OTk2IDMxMC40NCA0Ny45NzRRMzE0Ljk3NiA1MC42MiAzMTcu
NDk2IDU1LjQwOFEzMjAuMDE2IDYwLjE5NiAzMjAuMDE2IDY2LjU4VjcwLjAyNEgyODguODUyMDAwMDAwMDAwMDNRMjg5LjAyMDAwMDAwMDAwMDA0IDc0Lj
g5NiAyOTIuMjk2MDAwMDAwMDAwMDUgNzcuODM2UTI5NS41NzIgODAuNzc2IDMwMC4zNiA4MC43NzZRMzA1LjA2NCA4MC43NzYgMzA3LjMzMiA3OC43MTc5
OTk5OTk5OTk5OVEzMDkuNiA3Ni42NiAzMTAuNzc2IDc0LjA1NkwzMTguNzU2MDAwMDAwMDAwMDMgNzguMTcyUTMxNy41ODAwMDAwMDAwMDAwNCA4MC40NC
AzMTUuMzU0MDAwMDAwMDAwMDQgODMuMDAyUTMxMy4xMjgwMDAwMDAwMDAwNCA4NS41NjQgMzA5LjQzMiA4Ny4zN1EzMDUuNzM2MDAwMDAwMDAwMDUgODku
MTc2IDMwMC4xMDggODkuMTc2Wk0yODguOTM2MDAwMDAwMDAwMDQgNjIuNzE1OTk5OTk5OTk5OTk0SDMxMC4xODgwMDAwMDAwMDAwNVEzMDkuODUyMDAwMD
AwMDAwMDMgNTguNTk5OTk5OTk5OTk5OTk0IDMwNy4wMzggNTYuMTYzOTk5OTk5OTk5OTk0UTMwNC4yMjQwMDAwMDAwMDAwNSA1My43Mjc5OTk5OTk5OTk5
OTQgMjk5Ljc3MjAwMDAwMDAwMDA1IDUzLjcyNzk5OTk5OTk5OTk5NFEyOTUuMTUyMDAwMDAwMDAwMDQgNTMuNzI3OTk5OTk5OTk5OTk0IDI5Mi4zOCA1Ni
4xNjM5OTk5OTk5OTk5OTRRMjg5LjYwOCA1OC41OTk5OTk5OTk5OTk5OTQgMjg4LjkzNjAwMDAwMDAwMDA0IDYyLjcxNTk5OTk5OTk5OTk5NFpNMzI5Ljky
ODAwMDAwMDAwMDA1IDg4LjBWNDYuNTA0SDMzOS40MjAwMDAwMDAwMDAxVjUxLjI5MTk5OTk5OTk5OTk5NEgzNDAuODQ4MDAwMDAwMDAwMDdRMzQxLjc3Mj
AwMDAwMDAwMDA1IDQ4LjY4Nzk5OTk5OTk5OTk5NSAzNDMuOTU2IDQ3LjUxMlEzNDYuMTQwMDAwMDAwMDAwMDQgNDYuMzM2IDM0OS4xNjQwMDAwMDAwMDAw
NCA0Ni4zMzZIMzU0LjIwNDAwMDAwMDAwMDA2VjU0LjkwMzk5OTk5OTk5OTk5NkgzNDguOTk2MDAwMDAwMDAwMDRRMzQ0Ljc5NjAwMDAwMDAwMDA1IDU0Lj
kwMzk5OTk5OTk5OTk5NiAzNDIuMTkyMDAwMDAwMDAwMDYgNTcuMTI5OTk5OTk5OTk5OTk1UTMzOS41ODgwMDAwMDAwMDAxIDU5LjM1NTk5OTk5OTk5OTk5
NSAzMzkuNTg4MDAwMDAwMDAwMSA2My45NzZWODguMFoiIGZpbGw9IiMxMDI4M0EiLz48cGF0aCBkPSJNMjA5LjQzIDE0MC4wIDIwNy4zMyAxMTAuNjg0SD
IxMS40NDZMMjEyLjQ5NiAxMjcuNzM2TDIxMi45NTggMTM1LjI1NEgyMTMuMjk0TDIxNi42MTIgMTE3Ljc4MkgyMjEuMjc0TDIyNC41OTIgMTM1LjI1NEgy
MjQuOTI4TDIyNS4zOSAxMjcuNzM2TDIyNi40ODIgMTEwLjY4NEgyMzAuNDNMMjI4LjMzIDE0MC4wSDIyMi4wM0wyMTkuMDQ4IDEyMy4wMzJIMjE4LjcxMk
wyMTUuNzMgMTQwLjBaTTI0NC4zMzIgMTQwLjBWMTEwLjY4NEgyNjIuNjg2VjExNC42MzJIMjQ5LjAzNlYxMjMuMTU4SDI2Mi4xODJWMTI3LjEwNkgyNDku
MDM2VjEzNi4wNTJIMjYyLjY4NlYxNDAuMFpNMjc4LjY0NiAxMTAuNjg0SDI4OC43NjgwMDAwMDAwMDAwM1EyOTIuNzU4MDAwMDAwMDAwMDQgMTEwLjY4NC
AyOTQuOTYzIDExMi43NDE5OTk5OTk5OTk5OVEyOTcuMTY4IDExNC44IDI5Ny4xNjggMTE4LjM3UTI5Ny4xNjggMTIwLjkzMiAyOTUuOTA4IDEyMi40NDRR
Mjk0LjY0OCAxMjMuOTU2IDI5Mi41MDYwMDAwMDAwMDAwMyAxMjQuNTg2VjEyNC43OTU5OTk5OTk5OTk5OVEyOTUuMDY4MDAwMDAwMDAwMDQgMTI1LjM4NC
AyOTYuNjIyMDAwMDAwMDAwMDcgMTI3LjA0M1EyOTguMTc2MDAwMDAwMDAwMDQgMTI4LjcwMiAyOTguMTc2MDAwMDAwMDAwMDQgMTMxLjcyNlEyOTguMTc2
MDAwMDAwMDAwMDQgMTMzLjUzMiAyOTcuNTg4IDEzNS4wNDRRMjk3LjAgMTM2LjU1NiAyOTUuOTA4IDEzNy42NjlRMjk0LjgxNjAwMDAwMDAwMDAzIDEzOC
43ODIgMjkzLjI4MyAxMzkuMzkxMDAwMDAwMDAwMDJRMjkxLjc1IDE0MC4wIDI4OS45MDIwMDAwMDAwMDAwNCAxNDAuMEgyNzguNjQ2Wk0yODguNDc0MDAw
MDAwMDAwMDUgMTM2LjM4OFEyOTAuODI2IDEzNi4zODggMjkyLjA4NiAxMzUuNDIyUTI5My4zNDYgMTM0LjQ1NiAyOTMuMzQ2IDEzMi4zMTRWMTMwLjgwMl
EyOTMuMzQ2IDEyOC42NiAyOTIuMDg2IDEyNy42OTM5OTk5OTk5OTk5OVEyOTAuODI2IDEyNi43MjggMjg4LjQ3NDAwMDAwMDAwMDA1IDEyNi43MjhIMjgz
LjI2NlYxMzYuMzg4Wk0yODcuODAyIDEyMy4yODM5OTk5OTk5OTk5OVEyOTAuMDI4IDEyMy4yODM5OTk5OTk5OTk5OSAyOTEuMTgzIDEyMi40MjNRMjkyLj
MzOCAxMjEuNTYyIDI5Mi4zMzggMTE5LjU0NTk5OTk5OTk5OTk5VjExOC4wMzM5OTk5OTk5OTk5OVEyOTIuMzM4IDExNi4wMTggMjkxLjE4MyAxMTUuMTU3
UTI5MC4wMjggMTE0LjI5NTk5OTk5OTk5OTk5IDI4Ny44MDIgMTE0LjI5NTk5OTk5OTk5OTk5SDI4My4yNjZWMTIzLjI4Mzk5OTk5OTk5OTk5WiIgZmlsbD
0iIzMzNDc1QSIvPjwvc3ZnPgo="""


def _donnees(mime, base64):
    return f"data:{mime};base64,{base64.replace(chr(10), '')}"


CSS = "".join(f"@font-face {{ font-family: '{famille}'; font-weight: {graisse}; src: url({_donnees('font/woff2', b)}) "
              "format('woff2') }\n" for famille, graisse, b in _POLICES) + STYLE
LOGO = (f'<div class="logo"><img class="nuit" src="{_donnees("image/svg+xml", _LOGO_NUIT)}" alt="Amer Web">'
        f'<img class="jour" src="{_donnees("image/svg+xml", _LOGO_JOUR)}" alt="Amer Web"></div>')
