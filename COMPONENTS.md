# Components and provenance

## Original work

The root [license](LICENSE) covers the original IX-Julius software and documentation by Bryce Lovell. Existing grants and third-party terms remain separate.

## Live engines

Both pinned engine distributions are included as extracted files under vendor/IX-Zero-main and vendor/IX-Vincent-main. The original input archive SHA-256 and embedded commit were verified before extraction. [Source validation](julius/bundled.py) pins [the distribution manifest](vendor/SOURCES.json) and checks every engine file against its digest before live use. The original coordinator and worker protocol in julius/live.py are retained. A hash establishes consistency, not trustworthiness. The included engines and host must still be trusted.

| Engine | Pinned revision | ZIP SHA-256 |
|---|---|---|
| [IX-Zero](https://github.com/BryceWDesign/IX-Zero) | eb6eb0d7c3973ffd0a3f3e33d05e5d14cb8f4070 | 0a8883e49c0ffdbb1bd0544b6c6f3ecbf39b1484af84a762aebf297aa7452e89 |
| [IX-Vincent](https://github.com/BryceWDesign/IX-Vincent) | 3d3a076c85603db7313e8213820faab29f5b7cc3 | d3f2a3cf8929c216b43da5226917f9d0af8154fa4a0611f0ad2ec5f3fdf2cdf0 |

The project links identify provenance, not runtime requirements. All original source-distribution content and licenses are retained under vendor/. Vincent documentation and diagnostic log filenames were editorially normalized; local toolchain prefixes in archived logs were redacted. The [publication provenance ledger](vendor/PUBLICATION-PROVENANCE.json) identifies original and distributed hashes for each changed file. Original research protocol IDs and parent archive names remain in frozen records. Zero is unchanged. Existing cognitive receipt source anchors retain their original value; the distribution manifest has a separate integrity pin. Keep the included [Zero license](vendor/IX-Zero-main/LICENSE), [Zero component addendum](vendor/IX-Zero-main/LICENSE-COMPONENTS.md), [Zero notices](vendor/IX-Zero-main/NOTICE.md), and [Vincent license](vendor/IX-Vincent-main/LICENSE) intact. The original IX-Sally narrow grant and IX interpreter MIT notice remain as provided by Zero. No additional commercial or third-party rights are granted by Julius. Distribution is subject to the copyright holder holding the necessary rights. The optional parent-only neural and browser dependencies are not bundled; the Julius integrated execution paths use the standard library.

## ARC evaluation data

The unchanged arc17.zip includes public evaluation data from [ARC-AGI by François Chollet](https://github.com/fchollet/ARC-AGI), upstream revision 399030444e0ab0cc8b4e199870fb20b863846f34, obtained through the Vincent research archive. Its Apache License 2.0 is included inside arc17.zip as LICENSE. The Julius license does not replace it. See the [Study 17 record](history/study17/README.md).

## English vocabulary

The original definitions in lexicon/senses.txt are separate from the spelling list. The modified spelling index in lexicon/words.txt.gz derives from the English US Hunspell dictionary distributed with SCOWL notices. The source was /usr/share/hunspell/en_US.dic in the build environment. The conversion removed flags, excluded nonalphabetic stems and entries marked no-suggest or compound-only (flags ! and c), applied case folding, deduplicated and compressed the sorted list. All original third-party terms and permissions for those words remain in effect. Retain the [copyright and permission notices](lexicon/SCOWL-NOTICES.txt) with the list and supporting documentation. No Urban Dictionary or Wiktionary entries were imported.
