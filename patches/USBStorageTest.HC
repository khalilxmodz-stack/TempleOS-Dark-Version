#help_index "USB Storage Test"

// Run DrvRep first, then pass the mounted USB drive letter.
// Example: USBStorageWriteTest('D');
public U0 USBStorageWriteTest(U8 drv_let='D')
{
  U8 *filename=MStrPrint("%C:/USB_PERSISTENCE_TEST.TXT",drv_let);
  U8 payload[]="TempleOS USB storage persistence check 2026.\n";
  U8 *readback;
  I64 size=0;

  if (FileWrite(filename,payload,sizeof(payload))) {
    readback=FileRead(filename,&size);
    if (readback && size==sizeof(payload) &&
          !MemCmp(readback,payload,sizeof(payload)))
      "USB file write/read test passed on %C:.\n",drv_let;
    else
      PrintErr("USB file read-back check failed on %C:.\n",drv_let);
    Free(readback);
  } else
    PrintErr("USB FileWrite failed on %C:. Check the drive letter and filesystem.\n",
          drv_let);
  Free(filename);
}

// Run this after reboot to verify the saved file still exists on the USB disk.
public U0 USBStorageVerifyTest(U8 drv_let='D')
{
  U8 *filename=MStrPrint("%C:/USB_PERSISTENCE_TEST.TXT",drv_let);
  U8 expected[]="TempleOS USB storage persistence check 2026.\n";
  U8 *readback;
  I64 size=0;

  readback=FileRead(filename,&size);
  if (readback && size==sizeof(expected) &&
        !MemCmp(readback,expected,sizeof(expected)))
    "USB persistence verified after reboot on %C:.\n",drv_let;
  else
    PrintErr("USB persistence verification failed on %C:.\n",drv_let);
  Free(readback);
  Free(filename);
}
