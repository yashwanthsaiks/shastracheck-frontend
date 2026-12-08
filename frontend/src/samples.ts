export interface SampleManuscript {
    id: string;
    title: string;
    subtitle: string;
    text: string;
}

export const SAMPLE_MANUSCRIPTS: SampleManuscript[] = [
    {
        id: "canon-and-synonym",
        title: "Classical Verse + Synonym Patchwriting",
        subtitle: "Tests Brihatrayi whitelist alongside Guduchi / Tinospora synonym overlap",
        text: `samadoṣaḥ samāgniśca samadhātumalākriyaḥ | prasannātmendriyamanaḥ svastha ityabhidhīyate ||

Guduchi and Tinospora cordifolia are widely investigated in Ayurvedic and clinical studies for immunomodulatory and glycemic support in type 2 diabetes mellitus.
When evaluating botanical formulations, researchers examine digestive fire and dosha balance alongside standard laboratory biomarkers.`,
    },
    {
        id: "ashwagandha-sandhivata",
        title: "Ashwagandha & Sandhivata Draft",
        subtitle: "Tests Sanskrit/Latin canonicalization and semantic similarity",
        text: `Withania somnifera root extracts have been studied for anti-inflammatory and adaptogenic properties in joint degeneration and knee osteoarthritis.
In this preliminary review, we compare classical Rasayana principles with contemporary clinical trial outcomes.`,
    },
];