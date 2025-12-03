import sys
import re
import time

from PIL import Image


class ProgramError(RuntimeError):
    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


filename_tmpl = r'([a-zA-Z0-9]+)_([0-9]+)x([0-9]+)p([0-9]+).[a-zA-Z]+'


def decode_filename(filename):
    m = re.match(filename_tmpl, filename)
    if m is None:
        raise ValueError('bad filename: see help for explanation')
    nameid, x, y, bpp = m.groups()
    return str(nameid), int(x), int(y), int(bpp)


def create_filename(nameid, x, y, bpp):
    return f'{nameid}_{x}x{y}p{bpp}.pix'


def check_imgsz(glysz, imgsz):
    x, y = glysz
    w, h = imgsz
    return w % x == 0 and h % y == 0


def create_pxrepr(bpp):
    # mask
    m = (0xff00 >> bpp) & 0xff
    # scaler
    k = 8 - bpp
    return lambda px: bin((px & m) >> k)[2:].zfill(bpp)


def extract_glyph(glybpp, glyimg):
    x, y = glyimg.size
    pxrepr = create_pxrepr(glybpp)
    out = []
    for v in range(y):
        acc = ''
        for u in range(x):
            px = glyimg.getpixel((u, v))
            acc += pxrepr(px)
        out.append(acc)
    return out


def get_glyphs(glysz, glybpp, img):
    x, y = glysz
    w, h = img.size
    out = []
    for v in range(h // y):
        for u in range(w // x):
            glyimg = img.crop([x * u, y * v, x * u + x, y * v + y])
            out.append(extract_glyph(glybpp, glyimg))
    return out


def apply_drop(drop, rowmap):
    if drop == 0:
        return rowmap
    return [rows[:-drop] for rows in rowmap]


def apply_pad(pad, rowmap):
    if pad == 0:
        return rowmap
    return [rows + [rows[-1]] * pad for rows in rowmap]


def write_by_schema(fp, schema, info, rowmap):
    if schema == 'P':
        for i, gly in enumerate(rowmap):
            print('.', end='')
            if info != 'none':
                fp.write('\n')
            if info == 'all':
                fp.write(f'// glyph {i:02x}\n')
            for row in gly:
                fp.write(row)
                fp.write('\n')
    elif schema == 'A':
        rows = min([len(gly) for gly in rowmap])
        for i in range(rows):
            print('.', end='')
            if info != 'none':
                fp.write('\n')
            if info == 'all':
                fp.write(f'// row {i:02d}\n')
            for gly in rowmap:
                fp.write(gly[i])
                fp.write('\n')
    else:
        raise ProgramError(f'bad schema: {schema}', 8)


def parse_args():
    opts = {
        'info': 'all',
        'schema': 'P',
        'drop': 0,
        'pad': 0
    }
    filename = None
    _, *args = sys.argv
    for arg in args:
        if arg == '-h':
            see_help()
            sys.exit(0)
        if arg == '-n':
            print('no glyph headers')
            opts['info'] = 'header'
            continue
        if arg == '-x':
            print('export to memfile format')
            opts['info'] = 'none'
            continue
        
        m = re.match(r'-d([0-9])', arg)
        if m is not None:
            try:
                rows = int(m.group(1))
                print(f'drop {rows} last rows from all glyphs')
                opts['drop'] = rows
                continue
            except ValueError:
                raise ProgramError('bad -d value: should be 0 to 9', 4)
            except TypeError:
                raise ProgramError('no value passed to -d option', 5)
            
        m = re.match(r'-p([0-9])', arg)
        if m is not None:
            try:
                rows = int(m.group(1))
                print(f'pad last row {rows} times in all glyphs')
                opts['pad'] = rows
                continue
            except ValueError:
                raise ProgramError('bad -p value: should be 0 to 9', 4)
            except TypeError:
                raise ProgramError('no value passed to -p option', 5)

        m = re.match(r'-s([a-zA-Z])', arg)
        if m is not None:
            schema = m.group(1)
            if schema is None:
                raise ProgramError('no value passed to -s option', 6)
            if schema == 'h':
                see_schema_help()
                sys.exit(0)
            print(f'use schema {schema}')
            opts['schema'] = schema
            continue

        m = re.match(r'-.*', arg)
        if m is not None:
            raise ProgramError('bad arg: see help for available options', 1)
    
        if filename is None:
            filename = arg
        else:
            raise ProgramError('duplicate filename', 2)

    if filename is None:
        raise ProgramError('no filename', 3)
    return filename, opts


def fmt_comment(comment):
    lines = ['//   ' + line for line in comment.split('\n')]
    return '\n'.join(lines)


def see_help():
    print('romgen.py <[NAMEID]_[X]x[Y]p[BPP].[EXT]> [-h] [-n] [-x] [-dN]')
    print('          [-pN] [-sS]')
    print('  utility for creating ROM files from ordinary bitmaps')
    print('options:')
    print('  -h   display this help message and exit')
    print('  -n   no comments for each glyph')
    print('  -x   strip all comments')
    print('  -dN  drop N last rows from each glyph (Y-N), applied before pad')
    print('  -pN  pad each glyphs last row N times (Y+N), applied after drop')
    print('  -sS  use schema S, use "-sh" for schema help')


def see_schema_help():
    print('romgen schemas help')
    print('glpyhs order is left to right then next row eg.:')
    print('  0 1 2 3')
    print('  5 6 7 8')
    print('available schemas:')
    print('  -sh  display this help message and exit')
    print('  -sP  Plain (default)')
    print('       outputs rows in top to bottom order of each glyphs:')
    print('         GLYPH0_ROW0')
    print('         GLYPH0_ROW1')
    print('         GLYPH0_ROW2')
    print('         GLYPH0_ROW3')
    print('         GLYPH1_ROW0')
    print('         GLYPH1_ROW1')
    print('         ...')
    print('')
    print('  -sA  Alternate')
    print('       outputs row 0 of each glyph then row 1 of each glpyh etc.:')
    print('         GLYPH0_ROW0')
    print('         GLYPH1_ROW0')
    print('         GLYPH2_ROW0')
    print('         GLYPH3_ROW0')
    print('         GLYPH0_ROW1')
    print('         GLYPH1_ROW1')
    print('         GLYPH1_ROW1')
    print('         ...')


if __name__ == '__main__':
    try:
        infilename, opts = parse_args()
        nameid, x, y, bpp = decode_filename(infilename)
        ym = y - opts['drop'] + opts['pad']

        print(f'name: {nameid} glyph: size={x}x{y}->{x}x{ym} bpp={bpp}')

        img = Image.open(infilename).convert('L')
        if not check_imgsz((x, y), img.size):
            raise ProgramError('cannot divide image into glyphs', 7)
        
        comment = img.info['Comment'] or 'no info'
        
        pxfilename = create_filename(nameid, x, ym, bpp)
        with open(pxfilename, 'w') as fp:
            if opts['info'] != 'none':
                prog_args = ' '.join(sys.argv)
                fp.write(f'// - {nameid} -\n')
                fp.write(f'{fmt_comment(comment)}\n')
                fp.write(f'//   at {time.ctime()}\n')
                fp.write(f'//   size={x}x{ym} bpp={bpp}\n')
                fp.write(f'//   {prog_args}\n')

            rowmap = get_glyphs((x, y), bpp, img)
            rowmap = apply_drop(opts['drop'], rowmap)
            rowmap = apply_pad(opts['pad'], rowmap)
            write_by_schema(fp, opts['schema'], opts['info'], rowmap)

        print('')
        print(f'done -> {pxfilename}')
        sys.exit(0)
    except ProgramError as e:
        print(f'fatal: {e}')
        sys.exit(e.code)