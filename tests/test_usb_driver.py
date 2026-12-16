"""Tests for the USB MSC source patcher and protocol source."""
import tempfile
import unittest
from pathlib import Path

from tools.apply_source_patches import apply_source_patches


ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "patches/Kernel/BlkDev/USBMassStorage.HC"
NL = chr(10)
TAB = chr(9)
INDENT = TAB + "  "
INNER = TAB + "    "


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


class USBSourcePatchTests(unittest.TestCase):
    def test_driver_contains_uhci_bot_and_scsi_paths(self):
        source = DRIVER.read_text()
        for token in (
            "USBHCInit", "USBHCPortReset", "USBMSDEnumerate",
            "USB_MSC_CBW_SIGNATURE", "USB_MSC_CSW_SIGNATURE",
            "USB_SCSI_TEST_UNIT_READY", "USB_SCSI_REQUEST_SENSE",
            "USB_SCSI_READ_10", "USB_SCSI_WRITE_10",
            "USB_SCSI_SYNCHRONIZE_CACHE_10",
        ):
            with self.subTest(token=token):
                self.assertIn(token, source)

    def test_uhci_register_bits_and_dma_alignment(self):
        source = DRIVER.read_text()
        self.assertIn("#define UHCI_CMD_CONFIGURE             0x0040", source)
        self.assertIn("#define UHCI_STS_HALTED                0x0020", source)
        self.assertIn("#define UHCI_STS_W1C                   0x001F", source)
        self.assertIn("#define UHCI_PORT_CHANGE_BITS          0x000A", source)
        self.assertIn("MemPagAlloc(64)", source)
        self.assertIn("#define USB_MSD_MAX_TD                 520", source)
        self.assertIn("hc->buffer=hc->dma+0x4000", source)
        self.assertIn("(hc->dma_mem+sizeof(CMemBlk)+0xFFF)&~0xFFF", source)
        self.assertNotIn("UHCI_CONFIG", source)
        self.assertIn("OutU16(port,UHCI_PORT_RESET|UHCI_PORT_CHANGE_BITS)", source)
        self.assertIn("public U0 USBScan()", source)
        self.assertIn("USB_SCSI_REQUEST_SENSE", source)
        self.assertIn("if (scsi_status!=1)", source)
        persistence = (ROOT / "patches/USBStorageTest.HC").read_text()
        self.assertIn("USBStorageWriteTest", persistence)
        self.assertIn("USBStorageVerifyTest", persistence)
        self.assertIn("FileWrite", persistence)
        self.assertIn("FileRead", persistence)

    def test_patcher_is_idempotent_and_wires_block_io(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "Kernel/KernelA.HH",
                  "#define BDF_EXT_SIZE" + TAB*2 + "0x100" + NL
                  + "#define BDf_EXT_SIZE" + TAB*2 + "8" + NL)
            write(root / "Kernel/BlkDev/MakeBlkDev.HC",
                  '#include "DskATAId"' + NL + '#include "DskBlkDev"' + NL)
            write(root / "Kernel/BlkDev/DskBlkDev.HC",
                  "      case BDT_ATA:" + NL + TAB + "bd->max_reads=128;" + NL
                  + TAB + "bd->max_writes=1;" + NL
                  + TAB + "res=ATAInit(bd);" + NL + TAB + "break;" + NL
                  + "U0 BlkDevDel(CBlkDev *bd)" + NL + "{//Delete BlkDev" + NL
                  + "  DrvBlkDevDel(bd);" + NL + "}" + NL)
            read_case = (
                TAB + "case BDT_ATA:" + NL + TAB + "case BDT_ATAPI:" + NL
                + INDENT + "res=ATARBlks(dv,buf,blk,cnt);" + NL
                + INDENT + "break;"
            )
            write_case = (
                TAB + "case BDT_ATA:" + NL + TAB + "case BDT_ATAPI:" + NL
                + INDENT + "res=ATAWBlks(dv,buf,blk,cnt);" + NL
                + INDENT + "break;"
            )
            write(root / "Kernel/BlkDev/DskBlk.HC", read_case + NL + write_case)
            write(root / "Kernel/BlkDev/DskAddDev.HC",
                  "    case BDT_ATA:" + NL + "    case BDT_ATAPI:" + NL
                  + "      for (i=0;i<BLKDEVS_NUM;i++) {" + NL
                  + TAB + "  ATAReadBlks(bd,&mbr,0,1);" + NL
                  + TAB + "  ATAReadBlks(bd,&mbr,offset,1);" + NL
                  + TAB*2 + "  ATAReadBlks(bd,&br,dv->drv_offset,1);" + NL
                  + '    StreamPrint("#exe {Option(OPTf_WARN_PAREN,OFF);}");' + NL
                  + "    StreamDoc(kernel_cfg->add_dev);" + NL
                  + '    StreamPrint("#exe {Option(OPTf_WARN_PAREN,ON);}");' + NL
                  + "  };" + NL + "}")

            driver_source = DRIVER.read_text()
            persistence_test = (ROOT / "patches/USBStorageTest.HC").read_text()
            apply_source_patches(root, driver_source, persistence_test)
            first = {p.relative_to(root).as_posix(): p.read_text()
                     for p in root.rglob("*") if p.is_file()}
            apply_source_patches(root, driver_source, persistence_test)
            second = {p.relative_to(root).as_posix(): p.read_text()
                      for p in root.rglob("*") if p.is_file()}
            self.assertEqual(first, second)
            self.assertIn("USBMSDRead", second["Kernel/BlkDev/DskBlk.HC"])
            self.assertIn("USBMSDWrite", second["Kernel/BlkDev/DskBlk.HC"])
            self.assertIn("USBMassStorageInit", second["Kernel/BlkDev/DskAddDev.HC"])
            self.assertTrue((root / "Kernel/BlkDev/USBMassStorage.HC").is_file())
            self.assertEqual((root / "Kernel/BlkDev/USBStorageTest.HC").read_text(), persistence_test)
            self.assertIn("BlkDevAdd(bd,I64_MIN,FALSE,FALSE)", driver_source)


if __name__ == "__main__":
    unittest.main()
