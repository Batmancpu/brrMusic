package com.music.zenith.ui.screens

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.LruCache
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.VectorConverter
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.animateValueAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.music.zenith.data.settings.AppSettings
import androidx.compose.foundation.gestures.detectTapGestures
import com.music.zenith.ui.components.IosSlider
import com.music.zenith.ui.components.IosSwitch
import com.music.zenith.ui.components.LocalLiquidGlassEnabled
import com.music.zenith.ui.components.isGlassSupported
import com.music.zenith.ui.components.liquidGlass
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.toArgb
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Tune
import androidx.compose.animation.animateContentSize
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.material3.Icon
import androidx.compose.ui.zIndex
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.PointerInputScope
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Popup
import androidx.compose.ui.window.PopupProperties
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.UUID

internal data class AlbumCustom(
    val logo: String? = null,
    val removeBg: Boolean = true,
    val strength: Float = 0.25f,
    val scale: Float = 1f,
    val x: Float = 0f,
    val y: Float = 0f,
    val iconColor: Int? = null,
    val pageColor: Int? = null,
)

/** A logo kept in the library folder, with the settings it was saved with. */
internal data class SavedLogo(
    val path: String,
    val removeBg: Boolean = true,
    val strength: Float = 0.25f,
    val scale: Float = 1f,
    val x: Float = 0f,
    val y: Float = 0f,
    val iconColor: Int? = null,
    val pageColor: Int? = null,
)

object AlbumCustomizer {
    private const val PREFS = "album_customization"
    private val saved = mutableStateMapOf<String, AlbumCustom>()
    private var loaded = false
    internal var editingId by mutableStateOf<String?>(null)
        private set
    internal var draft by mutableStateOf(AlbumCustom())
    internal var panel by mutableStateOf<(@Composable () -> Unit)?>(null)
    private const val LIB_PREFS = "album_logo_library_meta"

    /** Logos saved before, newest first. Kept apart from [dir], which is wiped of anything unused. */
    internal val library = mutableStateListOf<SavedLogo>()

    @Composable
    fun Overlay() {
        panel?.invoke()
    }

    @Synchronized
    private fun ensure(context: Context) {
        if (loaded) return
        loaded = true
        loadLibrary(context)
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).all.forEach { (id, raw) ->
            runCatching {
                val o = JSONObject(raw as String)
                saved[id] = AlbumCustom(
                    logo = o.optString("logo").takeIf { it.isNotBlank() },
                    removeBg = o.optBoolean("removeBg", true),
                    strength = o.optDouble("strength", 0.25).toFloat(),
                    scale = o.optDouble("scale", 1.0).toFloat(),
                    x = o.optDouble("x", 0.0).toFloat(),
                    y = o.optDouble("y", 0.0).toFloat(),
                    iconColor = if (o.has("icon")) o.getInt("icon") else null,
                    pageColor = if (o.has("page")) o.getInt("page") else null,
                )
            }
        }
    }

    internal fun effective(context: Context, id: String): AlbumCustom? {
        ensure(context)
        return if (editingId == id) draft else saved[id]
    }

    fun start(context: Context, id: String) {
        ensure(context)
        // A logo saved before the library existed is kept in it too, so it stays
        // available once another logo replaces it on this album.
        saved[id]?.let { s -> s.logo?.let { keepLogo(context, it, s) } }
        draft = saved[id] ?: AlbumCustom()
        editingId = id
    }

    internal fun cancel(context: Context) {
        editingId = null
        clean(context)
    }

    internal fun save(context: Context) {
        val id = editingId ?: return
        val d = draft.let { cur -> cur.logo?.let { cur.copy(logo = keepLogo(context, it, cur)) } ?: cur }
        val editor = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
        if (d == AlbumCustom()) {
            saved.remove(id)
            editor.remove(id)
        } else {
            saved[id] = d
            val o = JSONObject()
                .put("removeBg", d.removeBg)
                .put("strength", d.strength.toDouble())
                .put("scale", d.scale.toDouble())
                .put("x", d.x.toDouble())
                .put("y", d.y.toDouble())
            d.logo?.let { o.put("logo", it) }
            d.iconColor?.let { o.put("icon", it) }
            d.pageColor?.let { o.put("page", it) }
            editor.putString(id, o.toString())
        }
        editor.apply()
        editingId = null
        clean(context)
    }

    private fun libDir(context: Context) = File(context.filesDir, "album_logo_library").apply { mkdirs() }

    private fun loadLibrary(context: Context) {
        val raw = context.getSharedPreferences(LIB_PREFS, Context.MODE_PRIVATE).getString("items", null) ?: return
        runCatching {
            val arr = JSONArray(raw)
            val items = (0 until arr.length()).mapNotNull { i ->
                val o = arr.optJSONObject(i) ?: return@mapNotNull null
                val path = o.optString("path")
                if (path.isBlank() || !File(path).isFile) return@mapNotNull null
                SavedLogo(
                    path = path,
                    removeBg = o.optBoolean("removeBg", true),
                    strength = o.optDouble("strength", 0.25).toFloat(),
                    scale = o.optDouble("scale", 1.0).toFloat(),
                    x = o.optDouble("x", 0.0).toFloat(),
                    y = o.optDouble("y", 0.0).toFloat(),
                    iconColor = if (o.has("icon")) o.getInt("icon") else null,
                    pageColor = if (o.has("page")) o.getInt("page") else null,
                )
            }
            library.clear()
            library.addAll(items)
        }
    }

    private fun persistLibrary(context: Context) {
        val arr = JSONArray()
        library.forEach {
            arr.put(
                JSONObject()
                    .put("path", it.path)
                    .put("removeBg", it.removeBg)
                    .put("strength", it.strength.toDouble())
                    .put("scale", it.scale.toDouble())
                    .put("x", it.x.toDouble())
                    .put("y", it.y.toDouble())
                    .apply {
                        it.iconColor?.let { c -> put("icon", c) }
                        it.pageColor?.let { c -> put("page", c) }
                    },
            )
        }
        context.getSharedPreferences(LIB_PREFS, Context.MODE_PRIVATE).edit()
            .putString("items", arr.toString())
            .apply()
    }

    /**
     * Puts [path] in the library folder (copied once, under the same file name) and records
     * the settings it is saved with. Returns the library path, or [path] if the copy failed.
     */
    private fun keepLogo(context: Context, path: String, d: AlbumCustom): String {
        val dst = File(libDir(context), File(path).name)
        if (dst.absolutePath != File(path).absolutePath && !dst.exists()) {
            runCatching { File(path).copyTo(dst) }
        }
        if (!dst.isFile) return path
        val entry = SavedLogo(
            dst.absolutePath, d.removeBg, d.strength, d.scale, d.x, d.y, d.iconColor, d.pageColor,
        )
        val i = library.indexOfFirst { it.path == entry.path }
        when {
            i < 0 -> library.add(0, entry)
            library[i] != entry -> library[i] = entry
            else -> return dst.absolutePath
        }
        persistLibrary(context)
        return dst.absolutePath
    }

    /** Drops a logo from the library; its file goes too unless an album or the open draft still uses it. */
    internal fun removeFromLibrary(context: Context, path: String) {
        library.removeAll { it.path == path }
        persistLibrary(context)
        if (saved.values.none { it.logo == path } && draft.logo != path) File(path).delete()
    }

    private fun dir(context: Context) = File(context.filesDir, "album_custom").apply { mkdirs() }

    private fun clean(context: Context) {
        val used = saved.values.mapNotNull { it.logo }.toSet()
        dir(context).listFiles()?.forEach { if (it.absolutePath !in used) it.delete() }
        val kept = used + library.map { it.path }
        libDir(context).listFiles()?.forEach { if (it.absolutePath !in kept) it.delete() }
    }

    internal suspend fun importLogo(context: Context, uri: Uri): String? = withContext(Dispatchers.IO) {
        runCatching {
            val resolver = context.contentResolver
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            resolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) }
            var sample = 1
            while (maxOf(bounds.outWidth, bounds.outHeight) / sample > 1200) sample *= 2
            val options = BitmapFactory.Options().apply { inSampleSize = sample }
            val bitmap = resolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, options) }
                ?: return@runCatching null
            val file = File(dir(context), "${UUID.randomUUID()}.png")
            file.outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
            file.absolutePath
        }.getOrNull()
    }
}

private val customLogoCache = LruCache<String, ImageBitmap>(8)

@Composable
private fun glassOn(): Boolean = LocalLiquidGlassEnabled.current && isGlassSupported()

@Composable
private fun jellyOn(): Boolean {
    val reduce by AppSettings.reduceAnimation.collectAsStateWithLifecycle()
    return glassOn() && !reduce
}

@Composable
private fun JellyHandle(offset: Animatable<Offset, *>) {
    val scope = rememberCoroutineScope()
    Box(
        Modifier
            .fillMaxWidth()
            .height(22.dp)
            .pointerInput(offset) {
                var raw = Offset.Zero
                val release: () -> Unit = {
                    scope.launch {
                        offset.animateTo(Offset.Zero, spring(dampingRatio = 0.38f, stiffness = 380f))
                    }
                }
                detectDragGestures(
                    onDragStart = { raw = Offset.Zero },
                    onDragEnd = release,
                    onDragCancel = release,
                ) { change, amount ->
                    change.consume()
                    raw += amount
                    val limit = 90.dp.toPx()
                    val target = Offset(
                        raw.x / (1f + kotlin.math.abs(raw.x) / limit),
                        raw.y / (1f + kotlin.math.abs(raw.y) / limit),
                    )
                    scope.launch { offset.snapTo(target) }
                }
            },
        contentAlignment = Alignment.Center,
    ) {
        Box(
            Modifier
                .size(width = 38.dp, height = 5.dp)
                .background(Color.White.copy(alpha = 0.35f), CircleShape),
        )
    }
}

private fun removeLogoBackground(src: Bitmap, strength: Float): Bitmap {
    val w = src.width
    val h = src.height
    val px = IntArray(w * h)
    src.getPixels(px, 0, w, 0, 0, w, h)
    val border = ArrayList<Int>((w + h) * 2)
    for (i in 0 until w) {
        border.add(i)
        border.add((h - 1) * w + i)
    }
    for (j in 0 until h) {
        border.add(j * w)
        border.add(j * w + w - 1)
    }
    val opaque = border.filter { (px[it] ushr 24) > 128 }
    if (opaque.size < border.size / 2) return src
    val dominant = opaque.groupBy { px[it] and 0xF0F0F0 }.maxByOrNull { it.value.size }!!.value
    val r = dominant.sumOf { (px[it] shr 16) and 0xFF } / dominant.size
    val g = dominant.sumOf { (px[it] shr 8) and 0xFF } / dominant.size
    val b = dominant.sumOf { px[it] and 0xFF } / dominant.size
    val limit = 20f + strength * 220f
    val limitSq = limit * limit
    val seen = BooleanArray(px.size)
    val stack = IntArray(px.size)
    var top = 0
    fun visit(i: Int) {
        if (seen[i]) return
        seen[i] = true
        val p = px[i]
        val dr = ((p shr 16) and 0xFF) - r
        val dg = ((p shr 8) and 0xFF) - g
        val db = (p and 0xFF) - b
        if ((p ushr 24) < 16 || dr * dr + dg * dg + db * db <= limitSq) {
            px[i] = p and 0x00FFFFFF
            stack[top++] = i
        }
    }
    border.forEach(::visit)
    while (top > 0) {
        val i = stack[--top]
        val x = i % w
        if (x > 0) visit(i - 1)
        if (x < w - 1) visit(i + 1)
        if (i >= w) visit(i - w)
        if (i < px.size - w) visit(i + w)
    }
    return Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888).also { it.setPixels(px, 0, w, 0, 0, w, h) }
}

@Composable
internal fun CustomAlbumLogo(browseId: String, data: AlbumCustom, title: String) {
    val path = data.logo ?: return
    val key = "$path|${data.removeBg}|${if (data.removeBg) data.strength else 0f}"
    val image by produceState(customLogoCache.get(key), key) {
        value = customLogoCache.get(key) ?: withContext(Dispatchers.Default) {
            runCatching {
                val src = BitmapFactory.decodeFile(path) ?: return@runCatching null
                val out = if (data.removeBg) removeLogoBackground(src, data.strength) else src
                out.asImageBitmap()
            }.getOrNull()
        }?.also { customLogoCache.put(key, it) }
    }
    val editing = AlbumCustomizer.editingId == browseId
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(96.dp)
            .then(
                if (editing) {
                    Modifier
                        .border(1.dp, Color.White.copy(alpha = 0.4f), RoundedCornerShape(14.dp))
                        .pointerInput(browseId) {
                            detectTransformGestures { _, pan, zoom, _ ->
                                val d = AlbumCustomizer.draft
                                AlbumCustomizer.draft = d.copy(
                                    scale = (d.scale * zoom).coerceIn(0.3f, 4f),
                                    x = (d.x + pan.x / density).coerceIn(-240f, 240f),
                                    y = (d.y + pan.y / density).coerceIn(-460f, 140f),
                                )
                            }
                        }
                } else {
                    Modifier
                },
            ),
        contentAlignment = Alignment.Center,
    ) {
        image?.let {
            Image(
                bitmap = it,
                contentDescription = title,
                contentScale = ContentScale.Fit,
                modifier = Modifier
                    .fillMaxWidth(0.7f)
                    .fillMaxHeight()
                    .graphicsLayer {
                        scaleX = data.scale
                        scaleY = data.scale
                        translationX = data.x.dp.toPx()
                        translationY = data.y.dp.toPx()
                    },
            )
        }
    }
}

@Composable
internal fun AlbumCustomizerHost(browseId: String) {
    val context = LocalContext.current
    DisposableEffect(browseId) {
        onDispose {
            if (AlbumCustomizer.editingId == browseId) AlbumCustomizer.cancel(context)
        }
    }
    if (AlbumCustomizer.editingId != browseId) return
    val scope = rememberCoroutineScope()
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) {
            scope.launch {
                AlbumCustomizer.importLogo(context, uri)?.let {
                    AlbumCustomizer.draft = AlbumCustomizer.draft.copy(logo = it, scale = 1f, x = 0f, y = 0f)
                }
            }
        }
    }
    BackHandler { AlbumCustomizer.cancel(context) }
    var tab by remember { mutableIntStateOf(0) }
    var hidden by remember { mutableStateOf(false) }
    val panel: @Composable () -> Unit = {
        Box(Modifier.fillMaxSize().zIndex(1f), contentAlignment = Alignment.BottomEnd) {
        val d = AlbumCustomizer.draft
        val shape = RoundedCornerShape(28.dp)
        val jelly = remember { Animatable(Offset.Zero, Offset.VectorConverter) }
        val jellyEnabled = jellyOn()
        val reduce by AppSettings.reduceAnimation.collectAsStateWithLifecycle()
        val lift by animateDpAsState(
            targetValue = if (hidden) 140.dp else 0.dp,
            animationSpec = if (reduce) snap() else spring(dampingRatio = 0.85f, stiffness = 380f),
            label = "customizerLift",
        )
        Box(
            Modifier
                .navigationBarsPadding()
                .padding(bottom = lift.coerceAtLeast(0.dp))
                .padding(12.dp)
                .graphicsLayer {
                    val o = jelly.value
                    val fx = (kotlin.math.abs(o.x) / size.width.coerceAtLeast(1f)).coerceAtMost(0.25f)
                    val fy = (kotlin.math.abs(o.y) / size.height.coerceAtLeast(1f)).coerceAtMost(0.25f)
                    translationX = o.x
                    translationY = o.y
                    scaleX = 1f + fx * 0.5f - fy * 0.35f
                    scaleY = 1f + fy * 0.5f - fx * 0.35f
                }
                .then(
                    if (glassOn()) {
                        Modifier.liquidGlass(shape, surfaceTint = Color.Black.copy(alpha = 0.45f))
                    } else {
                        Modifier
                            .background(Color(0xE61C1C1E), shape)
                            .border(1.dp, Color.White.copy(alpha = 0.14f), shape)
                    },
                )
                .clip(shape)
                .pointerInput(Unit) { detectTapGestures { } }
                .animateContentSize(
                    animationSpec = if (reduce) snap() else spring(dampingRatio = 0.85f, stiffness = 380f),
                ),
        ) {
        if (hidden) {
            Box(
                Modifier
                    .size(56.dp)
                    .clickable { hidden = false },
                contentAlignment = Alignment.Center,
            ) {
                Icon(Icons.Rounded.Tune, contentDescription = "Show customizer", tint = Color.White)
            }
        } else Column(
            Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 10.dp),
        ) {
            if (jellyEnabled) JellyHandle(jelly)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                listOf("Logo", "Icon color", "Page color").forEachIndexed { index, label ->
                    Text(
                        text = label,
                        color = Color.White,
                        fontSize = 13.sp,
                        modifier = Modifier
                            .clip(CircleShape)
                            .background(Color.White.copy(alpha = if (tab == index) 0.18f else 0f))
                            .clickable { tab = index }
                            .padding(horizontal = 14.dp, vertical = 8.dp),
                    )
                }
            }
            when (tab) {
                0 -> {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                        TextButton(onClick = {
                            picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                        }) { Text(if (d.logo == null) "Choose logo" else "Change logo") }
                        if (d.logo != null) {
                            TextButton(onClick = { AlbumCustomizer.draft = d.copy(logo = null) }) { Text("Remove logo") }
                        }
                    }
                    SavedLogoRow(d)
                    if (d.logo != null) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("Auto remove background", color = Color.White, fontSize = 13.sp, modifier = Modifier.weight(1f))
                            if (glassOn()) {
                                IosSwitch(checked = d.removeBg, onCheckedChange = { AlbumCustomizer.draft = AlbumCustomizer.draft.copy(removeBg = it) })
                            } else {
                                Switch(checked = d.removeBg, onCheckedChange = { AlbumCustomizer.draft = d.copy(removeBg = it) })
                            }
                        }
                        if (d.removeBg) {
                            var strength by remember(d.logo, d.strength) { mutableFloatStateOf(d.strength) }
                            CustomSlider("Strength", strength, 0f..1f, { strength = it }) {
                                AlbumCustomizer.draft = AlbumCustomizer.draft.copy(strength = strength)
                            }
                        }
                        CustomSlider("Size", d.scale, 0.3f..4f, { AlbumCustomizer.draft = d.copy(scale = it) })
                        CustomSlider("X", d.x, -240f..240f, { AlbumCustomizer.draft = d.copy(x = it) })
                        CustomSlider("Y", d.y, -460f..140f, { AlbumCustomizer.draft = d.copy(y = it) })
                    }
                }
                1 -> ColorEditor(d.iconColor) { AlbumCustomizer.draft = AlbumCustomizer.draft.copy(iconColor = it) }
                else -> ColorEditor(d.pageColor) { AlbumCustomizer.draft = AlbumCustomizer.draft.copy(pageColor = it) }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Row {
                    TextButton(onClick = { AlbumCustomizer.draft = AlbumCustom() }) { Text("Reset") }
                    TextButton(onClick = { hidden = true }) { Text("Hide") }
                }
                Row {
                    TextButton(onClick = { AlbumCustomizer.cancel(context) }) { Text("Cancel") }
                    TextButton(onClick = { AlbumCustomizer.save(context) }) { Text("Save") }
                }
            }
        }
        }
        }
    }
    val latestPanel by rememberUpdatedState(panel)
    DisposableEffect(Unit) {
        val host: @Composable () -> Unit = { latestPanel() }
        AlbumCustomizer.panel = host
        onDispose {
            if (AlbumCustomizer.panel === host) AlbumCustomizer.panel = null
        }
    }
}

@Composable
private fun SavedLogoRow(current: AlbumCustom) {
    val items = AlbumCustomizer.library
    if (items.isEmpty()) return
    Text(
        text = "Saved logos",
        color = Color.White.copy(alpha = 0.7f),
        fontSize = 12.sp,
        modifier = Modifier.padding(top = 4.dp, bottom = 6.dp),
    )
    Row(
        Modifier
            .fillMaxWidth()
            .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        items.toList().forEach { logo ->
            key(logo.path) { SavedLogoThumb(logo, selected = current.logo == logo.path) }
        }
    }
    Spacer(Modifier.height(6.dp))
}

@Composable
private fun SavedLogoThumb(logo: SavedLogo, selected: Boolean) {
    val context = LocalContext.current
    val image by produceState<ImageBitmap?>(null, logo.path, logo.removeBg, logo.strength) {
        value = withContext(Dispatchers.IO) {
            runCatching {
                val src = BitmapFactory.decodeFile(
                    logo.path,
                    BitmapFactory.Options().apply { inSampleSize = 4 },
                ) ?: return@runCatching null
                (if (logo.removeBg) removeLogoBackground(src, logo.strength) else src).asImageBitmap()
            }.getOrNull()
        }
    }
    val shape = RoundedCornerShape(14.dp)
    Box(
        Modifier
            .size(width = 84.dp, height = 56.dp)
            .clip(shape)
            .background(Color.White.copy(alpha = 0.08f), shape)
            .border(
                if (selected) 2.dp else 1.dp,
                if (selected) Color(0xFF0A84FF) else Color.White.copy(alpha = 0.18f),
                shape,
            )
            .pointerInput(logo.path) {
                detectTapGestures {
                    AlbumCustomizer.draft = AlbumCustomizer.draft.copy(
                        logo = logo.path,
                        removeBg = logo.removeBg,
                        strength = logo.strength,
                        scale = logo.scale,
                        x = logo.x,
                        y = logo.y,
                        iconColor = logo.iconColor,
                        pageColor = logo.pageColor,
                    )
                }
            },
        contentAlignment = Alignment.Center,
    ) {
        image?.let {
            Image(
                bitmap = it,
                contentDescription = null,
                contentScale = ContentScale.Fit,
                modifier = Modifier.fillMaxSize().padding(6.dp),
            )
        }
        Text(
            text = "×",
            color = Color.White,
            fontSize = 14.sp,
            modifier = Modifier
                .align(Alignment.TopEnd)
                .clip(CircleShape)
                .clickable { AlbumCustomizer.removeFromLibrary(context, logo.path) }
                .padding(horizontal = 7.dp, vertical = 1.dp),
        )
    }
}

@Composable
private fun CustomSlider(
    label: String,
    value: Float,
    range: ClosedFloatingPointRange<Float>,
    onChange: (Float) -> Unit,
    onFinished: () -> Unit = {},
) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(label, color = Color.White, fontSize = 12.sp, modifier = Modifier.width(72.dp))
        if (glassOn()) {
            val finished by rememberUpdatedState(onFinished)
            LaunchedEffect(value) {
                kotlinx.coroutines.delay(250)
                finished()
            }
            IosSlider(
                value = value,
                onValueChange = onChange,
                valueRange = range,
                modifier = Modifier.weight(1f),
            )
        } else {
            Slider(
                value = value,
                onValueChange = onChange,
                onValueChangeFinished = onFinished,
                valueRange = range,
                modifier = Modifier.weight(1f).height(38.dp),
            )
        }
    }
}

@Composable
private fun ColorEditor(color: Int?, onChange: (Int?) -> Unit) {
    val hsv = remember {
        FloatArray(3).also { android.graphics.Color.colorToHSV(color ?: 0xFF25BDF8.toInt(), it) }
    }
    var h by remember { mutableFloatStateOf(hsv[0]) }
    var s by remember { mutableFloatStateOf(hsv[1]) }
    var v by remember { mutableFloatStateOf(hsv[2]) }
    val change by rememberUpdatedState(onChange)
    fun emit() = change(Color.hsv(h, s, v).toArgb())
    val jelly = jellyOn()
    var pressed by remember { mutableStateOf(false) }
    val rad = Math.toRadians(h.toDouble())
    val thumbTarget = Offset(kotlin.math.cos(rad).toFloat() * s, kotlin.math.sin(rad).toFloat() * s)
    val thumbPos by animateValueAsState(
        targetValue = thumbTarget,
        typeConverter = Offset.VectorConverter,
        animationSpec = if (jelly) spring(dampingRatio = 0.5f, stiffness = 650f) else snap(),
        label = "wheelThumb",
    )
    val lift by animateFloatAsState(
        targetValue = if (pressed && jelly) 1.35f else 1f,
        animationSpec = spring(dampingRatio = 0.4f, stiffness = 500f),
        label = "wheelLift",
    )

    Column(
        Modifier.fillMaxWidth().padding(top = 12.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Canvas(
            Modifier
                .size(190.dp)
                .pointerInput(Unit) {
                    awaitPointerEventScope {
                        while (true) {
                            val event = awaitPointerEvent(PointerEventPass.Initial)
                            pressed = event.changes.any { it.pressed }
                        }
                    }
                }
                .pointerInput(Unit) {
                    trackTouch { p ->
                        val radius = size.width / 2f
                        val dx = p.x - radius
                        val dy = p.y - radius
                        val angle = Math.toDegrees(kotlin.math.atan2(dy, dx).toDouble()).toFloat()
                        h = (angle + 360f) % 360f
                        s = (kotlin.math.hypot(dx, dy) / radius).coerceIn(0f, 1f)
                        if (v < 0.15f) v = 1f
                        emit()
                    }
                },
        ) {
            val radius = size.minDimension / 2f
            drawCircle(
                Brush.sweepGradient(
                    listOf(Color.Red, Color.Yellow, Color.Green, Color.Cyan, Color.Blue, Color.Magenta, Color.Red),
                ),
            )
            drawCircle(Brush.radialGradient(listOf(Color.White, Color.White.copy(alpha = 0f)), radius = radius))
            drawCircle(Color.Black.copy(alpha = 1f - v))
            val thumb = center + thumbPos * radius
            val lag = (thumbTarget - thumbPos) * radius
            val stretch = (lag.getDistance() / 60.dp.toPx()).coerceAtMost(0.45f)
            val angle = Math.toDegrees(kotlin.math.atan2(lag.y, lag.x).toDouble()).toFloat()
            withTransform({
                rotate(angle, pivot = thumb)
                scale(lift * (1f + stretch), lift * (1f - stretch * 0.5f), pivot = thumb)
            }) {
                drawCircle(Color.hsv(h, s, v), radius = 13.dp.toPx(), center = thumb)
                drawCircle(Color.White, radius = 13.dp.toPx(), center = thumb, style = Stroke(3.dp.toPx()))
            }
        }
        Spacer(Modifier.height(16.dp))
        if (glassOn()) {
            IosSlider(
                value = v,
                onValueChange = {
                    v = it
                    emit()
                },
                valueRange = 0f..1f,
                activeColor = Color.hsv(h, s, 1f),
            )
        } else Canvas(
            Modifier
                .fillMaxWidth()
                .height(32.dp)
                .pointerInput(Unit) {
                    trackTouch { p ->
                        val r = size.height / 2f
                        v = ((p.x - r) / (size.width - 2 * r)).coerceIn(0f, 1f)
                        emit()
                    }
                },
        ) {
            val r = size.height / 2f
            drawRoundRect(
                Brush.horizontalGradient(listOf(Color.Black, Color.hsv(h, s, 1f))),
                cornerRadius = CornerRadius(r),
            )
            val thumb = Offset(r + v * (size.width - 2 * r), r)
            drawCircle(Color.hsv(h, s, v), radius = r - 2.dp.toPx(), center = thumb)
            drawCircle(Color.White, radius = r - 2.dp.toPx(), center = thumb, style = Stroke(3.dp.toPx()))
        }
    }
    Row(
        Modifier.fillMaxWidth().padding(vertical = 12.dp),
        horizontalArrangement = Arrangement.SpaceEvenly,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        listOf(0xFF25BDF8, 0xFFFF375F, 0xFFFF9F0A, 0xFF30D158, 0xFFBF5AF2, 0xFFFFFFFF, 0xFF1C2E40).forEach { raw ->
            Box(
                Modifier
                    .size(30.dp)
                    .clip(CircleShape)
                    .background(Color(raw))
                    .border(1.dp, Color.White.copy(alpha = 0.35f), CircleShape)
                    .clickable {
                        val out = FloatArray(3)
                        android.graphics.Color.colorToHSV(raw.toInt(), out)
                        h = out[0]
                        s = out[1]
                        v = out[2]
                        change(raw.toInt())
                    },
            )
        }
    }
    TextButton(onClick = { change(null) }) { Text(if (color == null) "Auto (active)" else "Use auto") }
}

private suspend fun PointerInputScope.trackTouch(onTouch: PointerInputScope.(Offset) -> Unit) {
    awaitEachGesture {
        val down = awaitFirstDown()
        down.consume()
        onTouch(down.position)
        while (true) {
            val event = awaitPointerEvent()
            val change = event.changes.firstOrNull { it.id == down.id } ?: break
            if (!change.pressed) break
            change.consume()
            onTouch(change.position)
        }
    }
}
