# Scientific & Engineering References — CardioTrace (Demo Edition)

References below are cited strictly for electrophysiological principles, vectorcardiographic lead derivation, AHA/ACCF/HRS ECG standardization, and QT rate-correction definitions. No external ECG waveforms or images are copied, traced, or digitized.

---

## 1. Synthetic ECG Modeling & Vectorcardiography

1. **McSharry PE, Clifford GD, Tarassenko L, Smith LA.** *A dynamical model for generating synthetic electrocardiogram signals.* IEEE Transactions on Biomedical Engineering. 2003 Mar;50(3):289–294.
   - PMID: `12669985` | DOI: `10.1109/TBME.2003.808805`
   - URLs: https://pubmed.ncbi.nlm.nih.gov/12669985/ | https://physionet.org/content/ecgsyn/1.0.0/
   - *Relevance*: Establishes deterministic phase-indexed synthetic ECG waveform modeling. CardioTrace extends this concept into a shared 3D cardiac dipole space using compactly supported $C^1/C^2$-smooth asymmetric Beta pulses to preserve clean isoelectric baselines and synchronized 12-lead projections.

2. **Dower GE.** *On deriving the electrocardiogram from vectorcardiographic leads.* Clinical Cardiology. 1980 Apr;3(2):87–95.
   - PMID: `6993081` | URL: https://pubmed.ncbi.nlm.nih.gov/6993081/
   - *Relevance*: Establishes the linear projection relationship between a 3D cardiac electrical dipole vector and the standard 12 scalar surface ECG leads.

3. **Kors JA, van Herpen G, Sittig AC, van Bemmel JH.** *Reconstruction of the Frank vectorcardiogram from standard electrocardiographic leads: diagnostic comparison of different methods.* European Heart Journal. 1990 Dec;11(12):1083–1092.
   - PMID: `2292255` | DOI: `10.1093/oxfordjournals.eurheartj.a059647`
   - URL: https://pubmed.ncbi.nlm.nih.gov/2292255/
   - *Relevance*: Demonstrates fidelity and limitations of linear transformations between orthogonal 3-axis VCG dipole coordinates and surface precordial/limb leads.

---

## 2. ECG Standardization, Lead Physics, Calibration & QT Correction

4. **Kligfield P, Gettes LS, Bailey JJ, et al.** *Recommendations for the standardization and interpretation of the electrocardiogram: part I: The electrocardiogram and its technology.* Circulation. 2007 Mar 13;115(10):1306–1324.
   - PMID: `17322457` | DOI: `10.1161/CIRCULATIONAHA.106.180200`
   - URL: https://pubmed.ncbi.nlm.nih.gov/17322457/
   - *Relevance*: Standard 25 mm/s horizontal speed, 10 mm/mV vertical gain, 1.0 mV × 200 ms calibration pulse, 4×3 + rhythm strip layout, digital sampling rates ($\ge 500$ Hz, ideally $\ge 1000$ Hz), Einthoven/Goldberger limb definitions, and Wilson Central Terminal referencing.

5. **Rautaharju PM, Surawicz B, Gettes LS, et al.** *AHA/ACCF/HRS recommendations for the standardization and interpretation of the electrocardiogram: part IV: the ST segment, T and U waves, and the QT interval.* Journal of the American College of Cardiology. 2009 Mar 17;53(11):982–991.
   - PMID: `19281931` | DOI: `10.1016/j.jacc.2008.12.014`
   - URL: https://pubmed.ncbi.nlm.nih.gov/19281931/
   - *Relevance*: Global multi-lead QT delineation principles and explicit rate-bias comparison between Bazett ($\text{QTc}_B = \text{QT}/\sqrt{\text{RR}}$, Bazett 1920) and Fridericia ($\text{QTc}_F = \text{QT}/\text{RR}^{1/3}$, Fridericia 1920).

---

## 3. Documented Biophysical Scope & Limitations

- A single fixed-origin 3D dipole projected onto idealized limb and precordial lead vectors is an educational abstraction of human torso volume conduction.
- Algebraic consistency of limb leads ($< 10^{-9}\text{ mV}$ Einthoven and Goldberger residuals) guarantees strict mathematical compliance with electrode-potential physics but does not prove physiological accuracy or clinical validity.
- CardioTrace is an original educational research prototype and is not a clinical diagnostic device.
