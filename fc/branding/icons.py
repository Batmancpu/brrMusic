"""Approved brrMusic glass artwork. Generate launcher assets in release workspace."""
from pathlib import Path
import base64
import io
from xml.etree import ElementTree as ET
from PIL import Image, ImageDraw, ImageFilter, ImageChops

MASTER = Path(__file__).resolve().parents[1] / 'icon' / 'approved-glass.webp'
MODES = ('default', 'light', 'gold', 'red', 'silver', 'dark')
# Independent, approved optical render for every opaque color variant.
# The original translucent master remains available as the optional Light Glass alias.
APPROVED = {mode: MASTER.parent / f'approved-{mode}.webp'
            for mode in ('default', 'gold', 'red', 'silver', 'dark')}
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


def background(mode='default'):
    # Package managers, Obtainium and launchers need an opaque default backing.
    color = '#00000000' if mode in ('light', 'dark') else '#FFFAFAFC'
    return vector('M 0 0 H 192 V 192 H 0 Z', color, '108dp')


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
    # Use the actual individually approved renders, not tinting or recoloring
    # the entire tile. Gold, ruby and silver each have their own refracted rim.
    if mode != 'light':
        with Image.open(APPROVED[mode]) as im:
            src = im.convert('RGBA')
        if src.size != (192,192):
            raise ValueError('Unexpected approved artwork size')
        if mode == 'dark':
            # Keep the previously requested smoky translucent glass and a
            # fully visible white note, with specular highlights intact.
            n = src.width
            alpha = Image.new('L', src.size)
            values = []
            for i,(r,g,b,_) in enumerate(src.getdata()):
                x,y = i % n,i // n
                rim = min(x,y,n-1-x,n-1-y)
                bright = max(0,min(1,(min(r,g,b)-145)/65))
                edge = max(0,1-rim/22)
                values.append(round(215+40*max(bright,edge)))
            alpha.putdata(values)
            src.putalpha(ImageChops.multiply(alpha,tile_mask(n)))
        return src
    # Optional translucent light variant retained from the previous release.
    with Image.open(MASTER) as im:
        src = im.convert('RGBA')
    n = src.width
    if src.size != (192,192):
        raise ValueError('Unexpected translucent artwork size')
    original = src.getchannel('A')
    smoothed = original.filter(ImageFilter.GaussianBlur(1.1))
    preserve = original.point(lambda a: 255 if a >= 240 else 0)
    src.putalpha(ImageChops.darker(Image.composite(original,smoothed,preserve),tile_mask(n)))
    return src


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
        'silver':('ic_silver_glass','ic_fc_silver_background','ic_fc_silver_foreground'),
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
        files[d/f'{bg}.xml']=background(mode)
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
    raster('default',512).save(app/'ic_launcher-playstore.png')

    # Keep the pre-existing alias identities so installed selections survive.
    manifest=app/'AndroidManifest.xml'
    text=manifest.read_text(encoding='utf-8')
    import re
    matches=re.findall(r'<activity-alias\s+android:name="\.LauncherDarkGlass"[\s\S]*?</activity-alias>',text)
    if len(matches)!=1:
        raise SystemExit('DarkGlass launcher alias changed upstream')
    block=matches[0]
    added='\n\n        '.join(block.replace('LauncherDarkGlass','Launcher'+v.title()+'Glass')
                               .replace('ic_dark_glass','ic_'+v+'_glass') for v in ('gold','red','silver'))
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
                      '    RedGlass("LauncherRedGlass", R.mipmap.ic_red_glass, R.string.app_icon_red_glass, R.drawable.fc_glass_preview_red),\n'
                      '    SilverGlass("LauncherSilverGlass", R.mipmap.ic_silver_glass, R.string.app_icon_silver_glass, R.drawable.fc_glass_preview_silver);')
    icon.write_text(text,encoding='utf-8')
    settings=app/'java/com/music/zenith/ui/screens/SettingsSheet.kt'
    text=settings.read_text(encoding='utf-8')
    text=replace_once(text,'setImageResource(option.iconRes)','setImageResource(option.previewRes ?: option.iconRes)') if text.count('setImageResource(option.iconRes)')==1 else text.replace('setImageResource(option.iconRes)','setImageResource(option.previewRes ?: option.iconRes)')
    settings.write_text(text,encoding='utf-8')
    strings=res/'values/strings.xml'
    text=strings.read_text(encoding='utf-8')
    text=replace_once(text,'<string name="app_icon_liquid_glass" translatable="false">Liquid Glass</string>',
                      '<string name="app_icon_liquid_glass" translatable="false">Translucent Glass</string>\n'
                      '    <string name="app_icon_gold_glass" translatable="false">Gold Glass</string>\n'
                      '    <string name="app_icon_red_glass" translatable="false">Red Glass</string>\n'
                      '    <string name="app_icon_silver_glass" translatable="false">Silver Glass</string>')
    ET.fromstring(text)
    strings.write_text(text,encoding='utf-8')
    # Keep repository SVG exports synchronized with the actual release assets.
    for mode in MODES:
        name = 'brrmusic.svg' if mode == 'default' else f'brrmusic-{mode}-glass.svg'
        (MASTER.parent/name).write_text(svg_asset(mode),encoding='utf-8')
    (MASTER.parent/'brrmusic-monochrome.svg').write_text(svg_asset(transparent=True),encoding='utf-8')
    print('Approved brrMusic glass: opaque white default, translucent, dark, gold, red and silver')


def cleanup(app):
    res=app/'res'
    for p in (res/'drawable-nodpi').glob('fc_glass_*.webp'):
        p.unlink()
    for mode in ('gold','red','silver'):
        for suffix in ('background','foreground'):
            (res/'drawable'/f'ic_fc_{mode}_{suffix}.xml').unlink(missing_ok=True)
        (res/'mipmap-anydpi'/f'ic_{mode}_glass.xml').unlink(missing_ok=True)
    for density in ('mdpi','hdpi','xhdpi','xxhdpi','xxxhdpi'):
        for mode in ('light','dark','gold','red','silver'):
            name='ic_liquid_glass' if mode=='light' else f'ic_{mode}_glass'
            (res/f'mipmap-{density}'/f'{name}.webp').unlink(missing_ok=True)
