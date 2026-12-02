package com.music.zenith.data.settings

/**
 * Pilihan pendengar untuk satu transisi: dari satu lagu ke lagu yang tepat setelahnya.
 * null berarti mengikuti pengaturan Automix global.
 */
data class MixPairConfig(
    /** Panjang overlap dalam bar (2, 4, 8, 16); 0 menyerahkannya ke planner; null mengikuti global. */
    val bars: Int? = null,
    /** Gaya transisi; null mengikuti global. */
    val style: AutomixTransitionStyle? = null,
)

/** Kunci pasangan lagu untuk [MixPairConfig]: "idKeluar>idMasuk". */
fun mixPairKey(outId: String, inId: String): String = "$outId>$inId"

/** Panjang transisi yang bisa dipilih di editor, dalam bar; 0 berarti Auto. */
val MixBarChoices: List<Int> = listOf(0, 2, 4, 8, 16)