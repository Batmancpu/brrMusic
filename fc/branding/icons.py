"""Approved brrMusic glass artwork. Generate launcher assets in release workspace."""
from pathlib import Path
import base64
import io
from xml.etree import ElementTree as ET
from PIL import Image, ImageDraw, ImageFilter, ImageChops

MASTER = Path(__file__).resolve().parents[1] / 'icon' / 'approved-glass.webp'
MODES = ('default', 'light', 'gold', 'red', 'dark')
# Smooth trace of the actual approved black note, for small alpha-only icons.
NOTE = ('M 75 71 C 75 64 79 61 85 58 L 135 38 C 140 36 143 38 143 44 '
        'L 142 122 C 142 134 130 143 118 145 C 108 146 102 140 103 132 '
        'C 104 122 116 113 130 111 C 133 110 134 109 134 106 L 134 75 '
        'C 134 71 133 70 129 72 L 88 87 C 84 89 83 91 83 96 L 83 137 '
        'C 82 149 72 158 62 160 C 51 161 45 155 47 145 '
        'C 49 135 61 129 72 127 C 74 127 75 125 75 122 Z')
NS = 'http://schemas.android.com/apk/res/android'


def vector(path, color, size='24dp', scale=1, offset=0):
    return (f'<vector xmlns:android="{NS}" android:width="{size}" android:height="{size}" '
            'android:viewportWidth="192" android:viewportHeight="192">'
            f'<group android:scaleX="{scale}" android:scaleY="{scale}" '
            f'android:translateX="{offset}" android:translateY="{offset}">'
            f'<path android:pathData="{path}" android:fillColor="{color}"/></group></vector>\n')


def mask(launcher=False):
    return vector(NOTE, '#FFFFFFFF', '108dp' if launcher else '24dp',
                  .74 if launcher else 1, 24.96 if launcher else 0)


def background():
    return vector('M 0 0 H 192 V 192 H 0 Z', '#00000000', '108dp')


def adaptive(bg, fg):
    return (f'<adaptive-icon xmlns:android="{NS}"><background android:drawable="@drawable/{bg}"/>'
            f'<foreground android:drawable="@drawable/{fg}"/>'
            '<monochrome android:drawable="@drawable/ic_logo"/></adaptive-icon>\n')


def bitmap(name):
    return f'<bitmap xmlns:android="{NS}" android:src="@drawable/{name}" android:gravity="fill"/>\n'


def tile_mask(size):
    m = Image.new('L', (size*3, size*3))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size*3-1, size*3-1),
                                       radius=round(size*.24*3), fill=255)
    return m.resize((size,size),Image.Resampling.LANCZOS)


def clamp(v):
    return max(0, min(255, round(v)))


def artwork(mode='default'):
    if mode not in MODES:
        raise ValueError(mode)
    with Image.open(MASTER) as im:
        src = im.convert('RGBA')
    n = src.width
    if src.size != (192,192):
        raise ValueError('Unexpected approved artwork size')
    # Smooth the quantized alpha in the frosted interior while retaining
    # opaque note/rim detail and the original silhouette.
    original = src.getchannel('A')
    smoothed = original.filter(ImageFilter.GaussianBlur(1.1))
    preserve = original.point(lambda a: 255 if a >= 240 else 0)
    src.putalpha(ImageChops.darker(Image.composite(original,smoothed,preserve),tile_mask(n)))
    if mode == 'default':
        return src
    if mode == 'light':
        # Same rainbow rim and note, white frost instead of translucent frost.
        white = Image.new('RGBA',src.size,(247,248,252,255))
        white.alpha_composite(src)
        white.putalpha(tile_mask(n))
        return white
    # Color variants retain the approved shape and thin note. The dark note
    # is selected by a bounded low-luminance mask, avoiding rainbow reflections.
    tile = tile_mask(n)
    result = Image.new('RGBA', src.size)
    pixels = []
    for i,(r,g,b,a) in enumerate(src.getdata()):
        x,y = i % n,i // n
        lum = .2126*r+.7152*g+.0722*b
        sat = max(r,g,b)-min(r,g,b)
        # The beam and both stems/bowls are within this narrow polygonal gate.
        gate = (44 <= x <= 145 and 35 <= y <= 163 and
                (x >= 73 or y >= 126) and (y >= 60 or x >= 80))
        note = max(0,min(1,(93-max(r,g,b))/35)) * max(0,min(1,(a-155)/60)) if gate else 0
        if mode == 'dark':
            # A smoky translucent interior; bright specular and chromatic rims
            # remain intact. Keep the musical mark fully white and legible.
            rim = min(x,y,n-1-x,n-1-y)
            strength = min(1,rim/20)
            neutral = max(0,1-sat/100)
            f = strength*neutral
            rgb = tuple(clamp(v*(1-f)+ (18+v*.18)*f) for v in (r,g,b))
            rgb = tuple(clamp(v*(1-note)+target*note) for v,target in zip(rgb,(250,252,255)))
            alpha = max(a,round(255*note))
        else:
            # Gold and red are opaque colored glass options. Preserve the
            # original note, highlights and optical depth with luminance mapping.
            tint = (244,188,77) if mode == 'gold' else (244,83,95)
            low = (82,40,7) if mode == 'gold' else (85,8,24)
            t = lum/255
            target = tuple(clamp(l+(h-l)*t) for l,h in zip(low,tint))
            hi = max(0,(t-.77)/.23)*.65
            target = tuple(clamp(v+(255-v)*hi) for v in target)
            strength = .83*(1-note)
            rgb = tuple(clamp(v*(1-strength)+z*strength) for v,z in zip((r,g,b),target))
            # Fill the frosted portion without filling outside the glass.
            rgb = tuple(clamp(v*(a/255)+z*(1-a/255)) for v,z in zip(rgb,tint))
            alpha = tile.getpixel((x,y))
        pixels.append((*rgb,alpha))
    result.putdata(pixels)
    return result


def raster(mode='default',size=192,circle=False):
    # Retain the original squircle in both legacy launcher slots.
    return artwork(mode).resize((size,size),Image.Resampling.LANCZOS)


def svg_asset(mode='default',transparent=False):
    if transparent:
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192"><path d="{NOTE}" fill="#fff"/></svg>\n'
    out = io.BytesIO()
    artwork(mode).save(out, 'PNG')
    encoded = base64.b64encode(out.getvalue()).decode('ascii')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'viewBox="0 0 192 192"><image width="192" height="192" xlink:href="data:image/png;base64,{encoded}"/></svg>\n')


def replace_once(s,old,new):
    if s.count(old)!=1:
        raise SystemExit(f'Icon overlay anchor changed: {old[:65]}')
    return s.replace(old,new,1)


def apply(app,shared):
    res=app/'res'
    d=res/'drawable'
    nodpi=res/'drawable-nodpi'
    nodpi.mkdir(exist_ok=True)
    modes={
        'default':('ic_launcher','ic_launcher_background','ic_launcher_foreground'),
        'light':('ic_liquid_glass','ic_zenith_glass_background','ic_zenith_glass_foreground'),
        'dark':('ic_dark_glass','ic_zenith_dark_glass_background','ic_zenith_dark_glass_foreground'),
        'gold':('ic_gold_glass','ic_fc_gold_background','ic_fc_gold_foreground'),
        'red':('ic_red_glass','ic_fc_red_background','ic_fc_red_foreground'),
    }
    files={d/'ic_logo.xml':mask(True),shared/'drawable/ic_logo.xml':mask(),
           d/'ic_notification_logo.xml':mask(),d/'splash_logo_dark_glass.xml':mask()}
    for mode,(name,bg,fg) in modes.items():
        art=artwork(mode)
        # Adaptive foreground has extra canvas for launcher masks/animations.
        padded=Image.new('RGBA',(512,512))
        icon=art.resize((304,304),Image.Resampling.LANCZOS)
        padded.paste(icon,(104,104))
        padded.save(nodpi/f'fc_glass_{mode}.webp','WEBP',lossless=True)
        art.save(nodpi/f'fc_glass_preview_{mode}.webp','WEBP',lossless=True)
        files[d/f'{bg}.xml']=background()
        files[d/f'{fg}.xml']=bitmap(f'fc_glass_{mode}')
        files[res/'mipmap-anydpi'/f'{name}.xml']=adaptive(bg,fg)
        if mode=='default':
            files[res/'mipmap-anydpi/ic_launcher_round.xml']=adaptive(bg,fg)
        for density,size in {'mdpi':48,'hdpi':72,'xhdpi':96,'xxhdpi':144,'xxxhdpi':192}.items():
            path=res/f'mipmap-{density}'
            path.mkdir(exist_ok=True)
            art.resize((size,size),Image.Resampling.LANCZOS).save(path/f'{name}.webp','WEBP',lossless=True)
            if mode=='default':
                art.resize((size,size),Image.Resampling.LANCZOS).save(path/'ic_launcher_round.webp','WEBP',lossless=True)
    for p,value in files.items():
        ET.fromstring(value)
        p.write_text(value,encoding='utf-8')
    for name,transparent in [('Logo.svg',False),('LogoTransparent.svg',True)]:
        p=app/'assets'/name
        if p.is_file():
            p.write_text(svg_asset(transparent=transparent),encoding='utf-8')
    raster('light',512).save(app/'ic_launcher-playstore.png')

    # Keep the pre-existing alias identities so installed selections survive.
    manifest=app/'AndroidManifest.xml'
    text=manifest.read_text(encoding='utf-8')
    import re
    matches=re.findall(r'<activity-alias\s+android:name="\.LauncherDarkGlass"[\s\S]*?</activity-alias>',text)
    if len(matches)!=1:
        raise SystemExit('DarkGlass launcher alias changed upstream')
    block=matches[0]
    added='\n\n        '.join(block.replace('LauncherDarkGlass','Launcher'+v.title()+'Glass')
                               .replace('ic_dark_glass','ic_'+v+'_glass') for v in ('gold','red'))
    manifest.write_text(replace_once(text,block,block+'\n\n        '+added),encoding='utf-8')
    ET.parse(manifest)
    icon=app/'java/com/music/zenith/AppIcon.kt'
    text=icon.read_text(encoding='utf-8')
    text=replace_once(text,'Default("LauncherDefault", R.mipmap.ic_launcher, R.string.app_icon_default),',
                      'Default("LauncherDefault", R.mipmap.ic_launcher, R.string.app_icon_default, R.drawable.fc_glass_preview_default),')
    text=replace_once(text,'R.drawable.ic_zenith_glass_foreground,','R.drawable.fc_glass_preview_light,')
    text=replace_once(text,'R.drawable.ic_zenith_dark_glass_foreground,\n    );',
                      'R.drawable.fc_glass_preview_dark,\n    ),\n'
                      '    GoldGlass("LauncherGoldGlass", R.mipmap.ic_gold_glass, R.string.app_icon_gold_glass, R.drawable.fc_glass_preview_gold),\n'
                      '    RedGlass("LauncherRedGlass", R.mipmap.ic_red_glass, R.string.app_icon_red_glass, R.drawable.fc_glass_preview_red);')
    icon.write_text(text,encoding='utf-8')
    settings=app/'java/com/music/zenith/ui/screens/SettingsSheet.kt'
    text=settings.read_text(encoding='utf-8')
    text=replace_once(text,'setImageResource(option.iconRes)','setImageResource(option.previewRes ?: option.iconRes)') if text.count('setImageResource(option.iconRes)')==1 else text.replace('setImageResource(option.iconRes)','setImageResource(option.previewRes ?: option.iconRes)')
    settings.write_text(text,encoding='utf-8')
    strings=res/'values/strings.xml'
    text=strings.read_text(encoding='utf-8')
    text=replace_once(text,'<string name="app_icon_liquid_glass" translatable="false">Liquid Glass</string>',
                      '<string name="app_icon_liquid_glass" translatable="false">White Glass</string>\n'
                      '    <string name="app_icon_gold_glass" translatable="false">Gold Glass</string>\n'
                      '    <string name="app_icon_red_glass" translatable="false">Red Glass</string>')
    ET.fromstring(text)
    strings.write_text(text,encoding='utf-8')
    # Keep repository SVG exports synchronized with the actual release assets.
    for mode in MODES:
        name = 'brrmusic.svg' if mode == 'default' else f'brrmusic-{mode}-glass.svg'
        (MASTER.parent/name).write_text(svg_asset(mode),encoding='utf-8')
    (MASTER.parent/'brrmusic-monochrome.svg').write_text(svg_asset(transparent=True),encoding='utf-8')
    print('Approved brrMusic glass: default, white, dark, gold and red')


def cleanup(app):
    res=app/'res'
    for p in (res/'drawable-nodpi').glob('fc_glass_*.webp'):
        p.unlink()
    for mode in ('gold','red'):
        for suffix in ('background','foreground'):
            (res/'drawable'/f'ic_fc_{mode}_{suffix}.xml').unlink(missing_ok=True)
        (res/'mipmap-anydpi'/f'ic_{mode}_glass.xml').unlink(missing_ok=True)
    for density in ('mdpi','hdpi','xhdpi','xxhdpi','xxxhdpi'):
        for mode in ('light','dark','gold','red'):
            name='ic_liquid_glass' if mode=='light' else f'ic_{mode}_glass'
            (res/f'mipmap-{density}'/f'{name}.webp').unlink(missing_ok=True)
