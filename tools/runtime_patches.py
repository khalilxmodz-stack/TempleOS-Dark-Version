#!/usr/bin/env python3
"""Patch TempleOS kernel/runtime sources for EdLite colors and mouse smoothing."""
from __future__ import annotations

import re
from pathlib import Path


def replace_once(source: str, old: str, new: str, label: str) -> str:
    if new in source:
        return source
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one patch anchor, found {count}")
    return source.replace(old, new, 1)


def patch_kernel_header(source: str) -> str:
    source = replace_once(
        source,
        "#define RWF_SCROLL\t8\n",
        "#define RWF_SCROLL\t8\n#define RWF_COLOR\t0x10 // Enable per-character color in raw output.\n",
        "KernelA.HH RWF_COLOR",
    )
    return replace_once(
        source,
        "public class CMsStateGlbls\n{\n"
        "  CD3I64 pos,\t\t//Position in pixels\n"
        "\tpos_text,\t//Position in text rows,cols\n"
        "\tpresnap,\n"
        "\toffset;\n"
        "  CD3\tscale;\n"
        "  F64\tspeed;",
        "public class CMsStateGlbls\n{\n"
        "  CD3I64 pos,\t\t//Position in pixels\n"
        "\tpos_text,\t//Position in text rows,cols\n"
        "\tpresnap,\n"
        "\toffset;\n"
        "  CD3\tscale;\n"
        "  CD3I64\ttarget;\t\t//Target position before pointer filtering.\n"
        "  F64\tsmooth_x,smooth_y;\t//Filtered screen coordinates.\n"
        "  I64\tsmooth_timestamp;\n"
        "  Bool\tsmooth_init;\n"
        "  F64\tspeed;",
        "KernelA.HH CMsStateGlbls",
    )


def patch_display(source: str) -> str:
    source = replace_once(
        source,
        "  I64 i,row,col;\n  U8 *ptr,*ptr1,*ptr2;",
        "  I64 i,row,col,plane,color;\n  U8 *ptr,*ptr1,*ptr2;",
        "Display.HC declarations",
    )
    source = replace_once(
        source,
        "      ptr[0]=ch;\n      ptr[1]=BLACK<<4+WHITE;",
        "      ptr[0]=ch;\n"
        "      if (text.raw_flags&RWF_COLOR)\n"
        "        ptr[1]=Fs->text_attr;\n"
        "      else\n"
        "        ptr[1]=BLACK<<4+WHITE;",
        "Display.HC text-mode color",
    )
    old = (
        "      ptr=ptr1=col+row*GR_WIDTH*FONT_HEIGHT>>3;\n"
        "      ptr+=text.vga_alias;\n"
        "      ptr1+=text.raw_scrn_image; //Write to cached image as well\n"
        "      ptr2=&text.font[ch&255];\n"
        "      for (i=0;i<FONT_HEIGHT;i++) {\n"
        "\t*ptr=*ptr1=rev_bits_table[*ptr2++];\n"
        "\tptr+=GR_WIDTH>>3;\n"
        "\tptr1+=GR_WIDTH>>3;\n"
        "      }"
    )
    new = (
        "      ptr=ptr1=col+row*GR_WIDTH*FONT_HEIGHT>>3;\n"
        "      ptr+=text.vga_alias;\n"
        "      ptr1+=text.raw_scrn_image; //Write to cached image as well\n"
        "      if (text.raw_flags&RWF_COLOR) {\n"
        "        color=Fs->text_attr&0x0F;\n"
        "        for (plane=1;plane<0x10;plane<<=1) {\n"
        "          OutU8(VGAP_IDX,VGAR_MAP_MASK);\n"
        "          OutU8(VGAP_DATA,plane);\n"
        "          ptr=col+row*GR_WIDTH*FONT_HEIGHT>>3;\n"
        "          ptr+=text.vga_alias;\n"
        "          ptr2=&text.font[ch&255];\n"
        "          for (i=0;i<FONT_HEIGHT;i++) {\n"
        "            if (color&plane)\n"
        "              *ptr=rev_bits_table[*ptr2++];\n"
        "            else {\n"
        "              *ptr=0;\n"
        "              ptr2++;\n"
        "            }\n"
        "            ptr+=GR_WIDTH>>3;\n"
        "          }\n"
        "        }\n"
        "        ptr2=&text.font[ch&255];\n"
        "        for (i=0;i<FONT_HEIGHT;i++) {\n"
        "          *ptr1=rev_bits_table[*ptr2++];\n"
        "          ptr1+=GR_WIDTH>>3;\n"
        "        }\n"
        "        OutU8(VGAP_IDX,VGAR_MAP_MASK);\n"
        "        OutU8(VGAP_DATA,0x0F);\n"
        "      } else {\n"
        "        OutU8(VGAP_IDX,VGAR_MAP_MASK);\n"
        "        OutU8(VGAP_DATA,0x0F);\n"
        "        ptr2=&text.font[ch&255];\n"
        "        for (i=0;i<FONT_HEIGHT;i++) {\n"
        "          *ptr=*ptr1=rev_bits_table[*ptr2++];\n"
        "          ptr+=GR_WIDTH>>3;\n"
        "          ptr1+=GR_WIDTH>>3;\n"
        "        }\n"
        "      }"
    )
    return replace_once(source, old, new, "Display.HC VGA color planes")


def patch_edlite(source: str) -> str:
    if '#include "EdLiteSyntax"' not in source:
        source = '#include "EdLiteSyntax"\n' + source
    source = replace_once(
        source,
        "  I64 ch,i,j,k,k2,cursor_col,cursor_row=-1;\n"
        "  U8 *st;\n"
        "  CLine *tmpl=cur_line;",
        "  I64 ch,i,j,k,k2,cursor_col,cursor_row=-1,lex_state=0;\n"
        "  U8 *st;\n"
        "  CLine *tmpl=cur_line,*lex_line;",
        "EdLiteUpdate declarations",
    )
    source = replace_once(
        source,
        "  text.raw_col=0;\n"
        "  for (i=0;i<text.rows/2;i++)\n"
        "    if (tmpl->last!=head)\n"
        "      tmpl=tmpl->last;\n"
        "  for (i=0;i<text.rows;i++) {",
        "  text.raw_col=0;\n"
        "  Fs->text_attr=BLACK<<4+WHITE;\n"
        "  for (i=0;i<text.rows/2;i++)\n"
        "    if (tmpl->last!=head)\n"
        "      tmpl=tmpl->last;\n"
        "  lex_line=head->next;\n"
        "  while (lex_line!=tmpl) {\n"
        "    lex_state=EdLiteLexStateUpdate(lex_line->line,lex_state);\n"
        "    lex_line=lex_line->next;\n"
        "  }\n"
        "  for (i=0;i<text.rows;i++) {",
        "EdLiteUpdate visible lexer state",
    )
    old_render = (
        "      st=tmpl->line;\n"
        "      k=0;\n"
        "      j=0;\n"
        "      while (ch=*st++) {\n"
        "\tif (ch=='\\t')\n"
        "\t  k2=(k+8)&~7;\n"
        "\telse\n"
        "\t  k2=k+1;\n"
        "\tif (line_start_col<=k<line_start_col+text.cols) {\n"
        "\t  '' ch;\n"
        "\t  j=k2-line_start_col;\n"
        "\t}\n"
        "\tk=k2;\n"
        "      }"
    )
    new_render = (
        "      st=tmpl->line;\n"
        "      j=0;\n"
        "      EdLiteRenderLine(st,line_start_col,&lex_state,&j);"
    )
    source = replace_once(source, old_render, new_render, "EdLiteUpdate line renderer")
    source = replace_once(
        source,
        "  I64 i,cnt=0,ch,sc,size,bin_size=0,line_start_col=0,cur_col=0,\n"
        "\told_raw_flags=text.raw_flags;",
        "  I64 i,cnt=0,ch,sc,size,bin_size=0,line_start_col=0,cur_col=0,\n"
        "\told_raw_flags=text.raw_flags,old_text_attr=Fs->text_attr;",
        "EdLite saved text attribute",
    )
    source = replace_once(
        source,
        "  text.raw_flags=text.raw_flags&~RWF_SCROLL|RWF_SHOW_DOLLAR;",
        "  text.raw_flags=text.raw_flags&~RWF_SCROLL|RWF_SHOW_DOLLAR|RWF_COLOR;",
        "EdLite enable raw colors",
    )
    return replace_once(
        source,
        "  text.raw_flags=text.raw_flags&~RWF_SHOW_DOLLAR|old_raw_flags&RWF_SHOW_DOLLAR;",
        "  Fs->text_attr=old_text_attr;\n"
        "  text.raw_flags=old_raw_flags;",
        "EdLite restore raw flags and attribute",
    )


def patch_mouse(source: str) -> str:
    if "U0 MsSmoothUpdate()" in source:
        return source
    pattern = re.compile(
        r"U0 MsUpdate\(I64 x,I64 y,I64 z,Bool l,Bool r\)\n"
        r"\{.*?\n\}\n\n(?=U0 MsSet)",
        re.DOTALL,
    )
    replacement = """U0 MsUpdate(I64 x,I64 y,I64 z,Bool l,Bool r)
{
  ms.presnap.x=ToI64(ms.scale.x*x)+ms.offset.x;
  ms.presnap.y=ToI64(ms.scale.y*y)+ms.offset.y;
  ms.presnap.z=ToI64(ms.scale.z*z)+ms.offset.z;
  if (ms_grid.snap) {
    ms.target.x=Trunc(ms.presnap.x/ms_grid.x)*ms_grid.x+ms_grid.x_offset;
    ms.target.y=Trunc(ms.presnap.y/ms_grid.y)*ms_grid.y+ms_grid.y_offset;
    ms.target.z=Trunc(ms.presnap.z/ms_grid.z)*ms_grid.z+ms_grid.z_offset;
  } else {
    ms.target.x=ms.presnap.x;
    ms.target.y=ms.presnap.y;
    ms.target.z=ms.presnap.z;
  }

  ms.target.x=ClampI64(ms.target.x,0,GR_WIDTH-1);
  ms.target.y=ClampI64(ms.target.y,0,GR_HEIGHT-1);
  if (l || r) {
    ms.smooth_x=ms.target.x;
    ms.smooth_y=ms.target.y;
    ms.smooth_init=TRUE;
  }
  ms.lb=l;
  ms.rb=r;
  LBEqu(&kbd.scan_code,SCf_MS_L_DOWN,ms.lb);
  LBEqu(&kbd.scan_code,SCf_MS_R_DOWN,ms.rb);
}

U0 MsSmoothUpdate()
{//Advance the filtered pointer once per window-manager frame.
  F64 dt,alpha;
  I64 now=GetTSC;
  if (!ms.smooth_init) {
    ms.smooth_x=ms.target.x;
    ms.smooth_y=ms.target.y;
    ms.smooth_init=TRUE;
  } else {
    if (cnts.time_stamp_freq>0)
      dt=(now-ms.smooth_timestamp)/(F64)cnts.time_stamp_freq;
    else
      dt=0.033;
    if (dt<0)
      dt=0;
    if (dt>0.05)
      dt=0.05;
    alpha=dt*18.0;
    if (alpha<0.08)
      alpha=0.08;
    if (alpha>0.85)
      alpha=0.85;
    ms.smooth_x+=(ms.target.x-ms.smooth_x)*alpha;
    ms.smooth_y+=(ms.target.y-ms.smooth_y)*alpha;
    if (Abs(ms.target.x-ms.smooth_x)<0.5)
      ms.smooth_x=ms.target.x;
    if (Abs(ms.target.y-ms.smooth_y)<0.5)
      ms.smooth_y=ms.target.y;
  }
  ms.smooth_timestamp=now;
  ms.pos.x=ClampI64(ToI64(ms.smooth_x),0,GR_WIDTH-1);
  ms.pos.y=ClampI64(ToI64(ms.smooth_y),0,GR_HEIGHT-1);
  ms.pos.z=ms.target.z;
  ms.pos_text.x=ms.pos.x/FONT_WIDTH;
  if (ms.pos_text.x>=text.cols) {
    ms.pos_text.x=text.cols-1;
    ms.pos.x=text.cols*FONT_WIDTH-1;
  }
  ms.pos_text.y=ms.pos.y/FONT_HEIGHT;
  if (ms.pos_text.y>=text.rows) {
    ms.pos_text.y=text.rows-1;
    ms.pos.y=text.rows*FONT_HEIGHT-1;
  }
}

"""
    patched, count = pattern.subn(replacement, source, count=1)
    if count != 1:
        raise RuntimeError(f"Mouse.HC: expected one MsUpdate function, found {count}")
    return patched


def patch_win(source: str) -> str:
    return replace_once(
        source,
        "  } else\n    ms.speed*=0.95;\n  if (gr.scrn_zoom!=1) {",
        "  } else\n    ms.speed*=0.95;\n  MsSmoothUpdate;\n  if (gr.scrn_zoom!=1) {",
        "Win.HC mouse smoothing frame hook",
    )



def patch_home_sys(source: str) -> str:
    include = '#include "/Kernel/BlkDev/USBStorageTest.HC"\n'
    if include not in source:
        source = include + source
    return replace_once(
        source,
        "StartUpTasks;\n",
        "StartUpTasks;\nUSBStorageAutoBootTest;\n",
        "HomeSys USB persistence test hook",
    )


def apply_runtime_patches(source: Path, syntax_source: str) -> None:
    targets = {
        "HomeSys.HC": patch_home_sys,
        "Kernel/KernelA.HH": patch_kernel_header,
        "Kernel/Display.HC": patch_display,
        "Kernel/EdLite.HC": patch_edlite,
        "Kernel/SerialDev/Mouse.HC": patch_mouse,
        "Adam/Win.HC": patch_win,
    }
    for relative, patch in targets.items():
        path = source / relative
        if not path.is_file():
            raise RuntimeError(f"Required TempleOS runtime source is missing: {relative}")
        original = path.read_text(encoding="latin1")
        updated = patch(original)
        if updated != original:
            path.write_text(updated, encoding="latin1", newline="")
    syntax_path = source / "Kernel/EdLiteSyntax.HC"
    if syntax_path.exists():
        if syntax_path.read_text(encoding="latin1") != syntax_source:
            raise RuntimeError("Kernel/EdLiteSyntax.HC already exists with different contents")
    else:
        syntax_path.write_text(syntax_source, encoding="latin1", newline="")
