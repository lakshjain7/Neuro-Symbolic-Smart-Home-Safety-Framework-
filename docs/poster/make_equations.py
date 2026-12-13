"""Render the Methodology equations as tight transparent PNGs (LaTeX style math, Times like glyphs). usage: python make_equations.py"""
import os
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
matplotlib.rcParams["mathtext.fontset"] = "stix"
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "eq"); os.makedirs(OUT, exist_ok=True)
EQ = {
 "e1": r"$D_i=\dfrac{1}{3}\sum_{k=0}^{2}\,P_{i+k}-\dfrac{1}{3}\sum_{k=1}^{3}\,P_{i-k},\qquad |D_i|>\max\left(3\sigma_D,\ 2\,\mathrm{W}\right)$",
 "e2": r"$0.15\leq\dfrac{\Delta P}{\Delta S}\leq 1.05,\qquad \mathrm{sign}(\Delta P)=\mathrm{sign}(\Delta S)$",
 "e3": r"$n_{AB}(d,w)=\sum_{a\in A}\mathbf{1}\left[\exists\,b\in B:\ d<t_b-t_a\leq d+w\right]$",
 "e4": r"$T=\max_{d,w}\ \dfrac{n_{AB}(d,w)-\mu_0(d,w)}{\sigma_0(d,w)},\qquad \mathrm{lift}=\dfrac{n_{AB}}{\mu_0}$",
 "e5": r"$p=\dfrac{1+\#\{m:\ T^{(m)}\geq T\}}{1+N}$",
 "e6": r"$P(c\mid h)=\dfrac{\sum_{b}\,K(h,b)\,N_{b,c}+\alpha}{\sum_{b}\,K(h,b)\,N_{b}+\alpha\,|C|},\qquad K(h,b)=\exp\left(-\dfrac{\delta(h,b)^{2}}{2\sigma_h^{2}}\right)$",
 "e7": r"$s=-\ln P(c\mid h),\qquad s_{\mathrm{follow}}=-k\ln(1-p)$",
 "e8": r"$\mathrm{Attn}(Q,K,V)=\mathrm{softmax}\left(\dfrac{QK^{\mathsf{T}}}{\sqrt{d_k}}+M\right)V$",
 "e9": r"$s_j=\dfrac{1}{2}\left[\ln\left(2\pi\sigma_j^{2}\right)+\dfrac{(x_j-\mu_j)^{2}}{\sigma_j^{2}}\right]$",
 "e10": r"$V=V_0-R\sum_{j}\,I_j,\qquad P>1.05\,V\,I$",
}
for k, v in EQ.items():
    fig = plt.figure(figsize=(8, 1), dpi=300); fig.text(0, 0.5, v, fontsize=14, va="center", ha="left")
    fig.savefig(os.path.join(OUT, k + ".png"), dpi=300, transparent=True, bbox_inches="tight", pad_inches=0.03); plt.close(fig)
print("ok")
