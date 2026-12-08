"""Single-source brrMusic note for Android vectors, SVG and raster exports."""
from xml.etree import ElementTree as ET

# Original double eighth-note silhouette, redrawn with balanced stems and bowls.
NOTE = ('M 35 37 C 35 34 36 32 39 31 L 73 20 C 76 19 78 21 78 24 '
        'L 78 65 C 78 73 71 79 63 80 C 55 81 50 77 51 71 '
        'C 52 65 58 61 67 60 L 69 60 L 69 38 L 44 46 L 44 77 '
        'C 44 85 37 91 29 92 C 21 93 16 89 17 83 '
        'C 18 77 25 73 33 72 L 35 72 Z')
# Center optically inside the adaptive icon's 66dp safe circle.
SCALE, TX, TY = .70, 20.2, 14.0
TILE = 'M 39 18 L 69 18 C 82 18 90 26 90 39 L 90 69 C 90 82 82 90 69 90 L 39 90 C 26 90 18 82 18 69 L 18 39 C 18 26 26 18 39 18 Z'
FULL = 'M 0 0 L 108 0 L 108 108 L 0 108 Z'
HIGHLIGHT = 'M 25 39 C 25 29 30 24 40 24 L 68 24 C 76 24 81 27 84 33'
PALETTES = {
    'default': (('#FFFFFF', '#F8F9FB', '#DDE2E9'), ('#101216', '#30343D', '#17191F'), '#FFFFFF', '#B6BEC9'),
    'light': (('#FFFFFF', '#F2F6FA', '#CDD8E7'), ('#11151E', '#384354', '#181E29'), '#FFFFFF', '#A6B8CD'),
    'dark': (('#414854', '#232830', '#101318'), ('#FFFFFF', '#DEE7F3', '#AAB9CB'), '#778595', '#101218'),
}
NS = 'http://schemas.android.com/apk/res/android'


def vector(body, width='108dp', gradient=True):
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<vector xmlns:android="{NS}" '
            + ('xmlns:aapt="http://schemas.android.com/aapt" ' if gradient else '')
            + f'android:width="{width}" android:height="{width}" android:viewportWidth="108" android:viewportHeight="108">\n'
            + body + '\n</vector>\n')


def solid(path, fill):
    return f'<path android:pathData="{path}" android:fillColor="{fill}"/>'


def gradient(path, colors, top, bottom, stroke=None):
    stops = ''.join(f'<item android:offset="{i/(len(colors)-1):g}" android:color="{color}"/>' for i,color in enumerate(colors))
    edge = f' android:strokeColor="{stroke}" android:strokeWidth="0.65" android:strokeLineJoin="round"' if stroke else ''
    return (f'<path android:pathData="{path}"{edge}><aapt:attr name="android:fillColor">'
            f'<gradient android:type="linear" android:startX="0" android:startY="{top}" android:endX="0" android:endY="{bottom}">{stops}</gradient></aapt:attr></path>')


def group(body, scale=SCALE, x=TX, y=TY):
    return f'<group android:scaleX="{scale}" android:scaleY="{scale}" android:translateX="{x}" android:translateY="{y}">{body}</group>'


def mask(launcher=False):
    # Notification and Compose marks stay pure alpha, never include a tile.
    return vector(group(solid(NOTE, '#FFFFFFFF'), SCALE if launcher else 1.03,
                        TX if launcher else 5.4, TY if launcher else -3.7),
                  '108dp' if launcher else '24dp', gradient=False)


def background(mode):
    base, _, _, _ = PALETTES[mode]
    return vector(gradient(FULL, base, 18, 90))


def foreground(mode, plate=False):
    base, ink, shine, edge = PALETTES[mode]
    body = gradient(TILE, base, 18, 90, edge) if plate else ''
    body += f'<path android:pathData="{HIGHLIGHT}" android:strokeColor="{shine}" android:strokeAlpha="0.65" android:strokeWidth="0.9" android:strokeLineCap="round"/>'
    body += group(solid(NOTE, '#28000000'), y=TY+1.8)
    body += group(gradient(NOTE, ink, 20, 92, '#65FFFFFF' if mode != 'dark' else '#A0FFFFFF'))
    return vector(body)


def adaptive(bg, fg):
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="{NS}">\n'
            f'    <background android:drawable="@drawable/{bg}" />\n'
            f'    <foreground android:drawable="@drawable/{fg}" />\n'
            '    <monochrome android:drawable="@drawable/ic_logo" />\n</adaptive-icon>\n')


def svg_asset(mode='default', transparent=False):
    base, ink, shine, edge = PALETTES[mode]
    def stops(colors):
        return ''.join(f'<stop offset="{i/(len(colors)-1):g}" stop-color="{c}"/>' for i,c in enumerate(colors))
    defs = (f'<defs><linearGradient id="tile" x1="0" y1="0" x2="0" y2="1">{stops(base)}</linearGradient>'
            f'<linearGradient id="ink" x1="0" y1="0" x2="0" y2="1">{stops(ink)}</linearGradient></defs>')
    tile = '' if transparent else (f'<path d="{TILE}" fill="url(#tile)" stroke="{edge}" stroke-width=".65"/>'
            f'<path d="{HIGHLIGHT}" fill="none" stroke="{shine}" stroke-opacity=".65" stroke-width=".9" stroke-linecap="round"/>')
    note = (f'<path d="{NOTE}" transform="translate({TX} {TY+1.8}) scale({SCALE})" fill="#000" opacity=".16"/>' if not transparent else '')
    note += f'<path d="{NOTE}" transform="translate({TX} {TY}) scale({SCALE})" fill="' + ('#FFFFFF' if transparent else 'url(#ink)') + '"' + ('' if transparent else ' stroke="#FFFFFF" stroke-opacity=".4" stroke-width=".65" stroke-linejoin="round"') + '/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="18 18 72 72">{defs}{tile}{note}</svg>\n'


def polygon(path, scale=1, x=0, y=0):
    """Flatten explicit absolute M/L/C/Z paths for Pillow supersampling."""
    tokens = iter(path.split()); points = []; start = current = (0,0)
    def pair():
        return float(next(tokens)), float(next(tokens))
    for command in tokens:
        if command == 'M':
            start = current = pair(); points.append(current)
        elif command == 'L':
            current = pair(); points.append(current)
        elif command == 'C':
            p0,p1,p2,p3 = current,pair(),pair(),pair()
            for i in range(1,33):
                t = i/32; u = 1-t
                points.append(tuple(u**3*p0[k]+3*u*u*t*p1[k]+3*u*t*t*p2[k]+t**3*p3[k] for k in (0,1)))
            current = p3
        elif command == 'Z':
            points.append(start)
        else:
            raise ValueError(command)
    return [(a*scale+x,b*scale+y) for a,b in points]


def raster(mode='default', size=512, circle=False):
    from PIL import Image, ImageDraw, ImageColor, ImageFilter
    n = max(512,size*2); s = n/72
    base,ink,shine,edge = PALETTES[mode]
    def coords(points):
        return [((a-18)*s,(b-18)*s) for a,b in points]
    def mask_for(path,scale=1,x=0,y=0):
        m = Image.new('L',(n,n))
        ImageDraw.Draw(m).polygon(coords(polygon(path,scale,x,y)),fill=255)
        return m
    def grad(colors,top,bottom):
        colors = [ImageColor.getrgb(c) for c in colors]
        strip = Image.new('RGB',(1,n)); values = []
        for i in range(n):
            t = min(1,max(0,((18+i/s)-top)/(bottom-top)))*(len(colors)-1)
            k = min(len(colors)-2,int(t)); f = t-k
            values.append(tuple(round(a+(b-a)*f) for a,b in zip(colors[k],colors[k+1])))
        strip.putdata(values)
        return strip.resize((n,n)).convert('RGBA')
    tile = Image.new('L',(n,n))
    draw = ImageDraw.Draw(tile)
    if circle:
        draw.ellipse((0,0,n-1,n-1),fill=255)
    else:
        draw.polygon(coords(polygon(TILE)),fill=255)
    out = grad(base,18,90)
    if not circle:
        ImageDraw.Draw(out).line(coords(polygon(TILE)),fill=edge,width=max(1,round(.65*s)),joint='curve')
    ImageDraw.Draw(out).line(coords(polygon(HIGHLIGHT)),fill=shine,width=max(1,round(.9*s)),joint='curve')
    shade = mask_for(NOTE,SCALE,TX,TY+1.8).filter(ImageFilter.GaussianBlur(.65*s)).point(lambda a:a*40//255)
    out.paste((0,0,0,255),(0,0,n,n),shade)
    note = mask_for(NOTE,SCALE,TX,TY)
    out.paste(grad(ink,20*SCALE+TY,92*SCALE+TY),(0,0),note)
    out.putalpha(tile)
    return out.resize((size,size),Image.Resampling.LANCZOS)


def apply(app,shared):
    res = app/'res'; d = res/'drawable'
    files = {
        d/'ic_launcher_background.xml':background('default'),
        d/'ic_launcher_foreground.xml':foreground('default'),
        d/'ic_zenith_glass_background.xml':background('light'),
        d/'ic_zenith_glass_foreground.xml':foreground('light',True),
        d/'ic_zenith_dark_glass_background.xml':background('dark'),
        d/'ic_zenith_dark_glass_foreground.xml':foreground('dark',True),
        d/'ic_logo.xml':mask(True),
        shared/'drawable/ic_logo.xml':mask(),
        d/'ic_notification_logo.xml':mask(),
        d/'splash_logo_dark_glass.xml':foreground('dark'),
    }
    for name,bg,fg in [
        ('ic_launcher','ic_launcher_background','ic_launcher_foreground'),
        ('ic_launcher_round','ic_launcher_background','ic_launcher_foreground'),
        ('ic_liquid_glass','ic_zenith_glass_background','ic_zenith_glass_foreground'),
        ('ic_dark_glass','ic_zenith_dark_glass_background','ic_zenith_dark_glass_foreground'),
    ]:
        files[res/'mipmap-anydpi'/f'{name}.xml'] = adaptive(bg,fg)
    for p,value in files.items():
        if not p.is_file():
            raise SystemExit(f'Icon overlay missing upstream resource: {p}')
        ET.fromstring(value)
        p.write_text(value,encoding='utf-8')
    for name,transparent in [('Logo.svg',False),('LogoTransparent.svg',True)]:
        p = app/'assets'/name
        if p.is_file():
            p.write_text(svg_asset(transparent=transparent),encoding='utf-8')
    for density,size in {'mdpi':48,'hdpi':72,'xhdpi':96,'xxhdpi':144,'xxxhdpi':192}.items():
        for name,circle in [('ic_launcher',False),('ic_launcher_round',True)]:
            p = res/f'mipmap-{density}'/f'{name}.webp'
            if not p.is_file():
                raise SystemExit(f'Icon overlay missing density resource: {p}')
            raster(size=size,circle=circle).save(p,'WEBP',lossless=True)
    raster(size=512).save(app/'ic_launcher-playstore.png')
    print('brrMusic note applied to all launcher, notification and shared logo resources')
