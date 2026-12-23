"""Tests for the TempleOS runtime patch layer."""
import tempfile
import unittest
from pathlib import Path

from tools.runtime_patches import apply_runtime_patches


class RuntimePatchTests(unittest.TestCase):
    def test_kernel_edlite_mouse_patches_are_applied_idempotently(self):
        syntax = "#define EDLITE_COLOR_KEYWORD PURPLE\nU0 EdLiteRenderLine() {}\n"
        fixtures = {
            "Kernel/KernelA.HH": (
                "#define RWF_SCROLL\t8\n"
                "public class CMsStateGlbls\n{\n"
                "  CD3I64 pos,\t\t//Position in pixels\n"
                "\tpos_text,\t//Position in text rows,cols\n"
                "\tpresnap,\n"
                "\toffset;\n"
                "  CD3\tscale;\n"
                "  F64\tspeed;\t\t//Output: How fast the user is moving it."
            ),
            "Kernel/Display.HC": (
                "  I64 i,row,col;\n  U8 *ptr,*ptr1,*ptr2;\n"
                "      ptr[0]=ch;\n      ptr[1]=BLACK<<4+WHITE;\n"
                "      ptr=ptr1=col+row*GR_WIDTH*FONT_HEIGHT>>3;\n"
                "      ptr+=text.vga_alias;\n"
                "      ptr1+=text.raw_scrn_image; //Write to cached image as well\n"
                "      ptr2=&text.font[ch&255];\n"
                "      for (i=0;i<FONT_HEIGHT;i++) {\n"
                "\t*ptr=*ptr1=rev_bits_table[*ptr2++];\n"
                "\tptr+=GR_WIDTH>>3;\n"
                "\tptr1+=GR_WIDTH>>3;\n"
                "      }"
            ),
            "Kernel/EdLite.HC": (
                "  I64 ch,i,j,k,k2,cursor_col,cursor_row=-1;\n"
                "  U8 *st;\n"
                "  CLine *tmpl=cur_line;\n"
                "  text.raw_col=0;\n"
                "  for (i=0;i<text.rows/2;i++)\n"
                "    if (tmpl->last!=head)\n"
                "      tmpl=tmpl->last;\n"
                "  for (i=0;i<text.rows;i++) {\n"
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
                "      }\n"
                "  I64 i,cnt=0,ch,sc,size,bin_size=0,line_start_col=0,cur_col=0,\n"
                "\told_raw_flags=text.raw_flags;\n"
                "  text.raw_flags=text.raw_flags&~RWF_SCROLL|RWF_SHOW_DOLLAR;\n"
                "  text.raw_flags=text.raw_flags&~RWF_SHOW_DOLLAR|old_raw_flags&RWF_SHOW_DOLLAR;"
            ),
            "Kernel/SerialDev/Mouse.HC": (
                "U0 MsUpdate(I64 x,I64 y,I64 z,Bool l,Bool r)\n"
                "{\n  ms.pos.x=x;\n  ms.pos.y=y;\n}\n\n"
                "U0 MsSet(I64 x)\n{\n}\n"
            ),
            "Adam/Win.HC": "  } else\n    ms.speed*=0.95;\n  if (gr.scrn_zoom!=1) {\n",
            "HomeSys.HC": "StartUpTasks;\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative, content in fixtures.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="latin1")
            apply_runtime_patches(root, syntax)
            first = {
                p.relative_to(root).as_posix(): p.read_text(encoding="latin1")
                for p in root.rglob("*") if p.is_file()
            }
            apply_runtime_patches(root, syntax)
            second = {
                p.relative_to(root).as_posix(): p.read_text(encoding="latin1")
                for p in root.rglob("*") if p.is_file()
            }
            self.assertEqual(first, second)
            self.assertIn("EdLiteRenderLine", second["Kernel/EdLite.HC"])
            self.assertIn("text.raw_flags&RWF_COLOR", second["Kernel/Display.HC"])
            self.assertIn("MsSmoothUpdate", second["Kernel/SerialDev/Mouse.HC"])
            self.assertIn("MsSmoothUpdate;", second["Adam/Win.HC"])
            self.assertEqual(syntax, second["Kernel/EdLiteSyntax.HC"])


if __name__ == "__main__":
    unittest.main()
