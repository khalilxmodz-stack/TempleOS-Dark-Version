#help_index "USB Storage Test"

// Manual test: run DrvRep, identify the USB drive letter, then call these.
public U0 USBStorageWriteTest(U8 drv_let='D')
{
  U8 *filename=MStrPrint("%C:/USBTEST.TXT",drv_let);
  U8 payload[]="TempleOS USB storage persistence check 2026.\n";
  U8 *readback;
  I64 size=0;

  // FileWrite returns the first allocated cluster, not a byte count.
  if (FileWrite(filename,payload,sizeof(payload)-1)) {
    readback=FileRead(filename,&size);
    if (readback && size==sizeof(payload)-1 &&
          !MemCmp(readback,payload,sizeof(payload)-1))
      "USB file write/read test passed on %C:.\n",drv_let;
    else
      PrintErr("USB file read-back check failed on %C:.\n",drv_let);
    Free(readback);
  } else
    PrintErr("USB FileWrite failed on %C:. Check the drive letter and filesystem.\n",
          drv_let);
  Free(filename);
}

// Run manually after reboot when USBTEST.TXT was written before reboot.
public U0 USBStorageVerifyTest(U8 drv_let='D')
{
  U8 *filename=MStrPrint("%C:/USBTEST.TXT",drv_let);
  U8 expected[]="TempleOS USB storage persistence check 2026.\n";
  U8 *readback;
  I64 size=0;

  readback=FileRead(filename,&size);
  if (readback && size==sizeof(expected)-1 &&
        !MemCmp(readback,expected,sizeof(expected)-1))
    "USB persistence verified after reboot on %C:.\n",drv_let;
  else
    PrintErr("USB persistence verification failed on %C:.\n",drv_let);
  Free(readback);
  Free(filename);
}

// The QEMU harness creates TEMPLEOS.TEST on its dedicated USB disk.
// First boot writes and verifies USBTEST.TXT, then writes USB_WRITE_READ_OK.
// After the harness resets the VM, this function verifies the original file
// and replaces the result with USB_PERSISTENCE_OK (or USB_PERSISTENCE_FAIL).
public U0 USBStorageAutoBootTest()
{
  CDrv *dv;
  CDirEntry de;
  I64 i,size;
  U8 drv_let=0,*marker=NULL,*filename=NULL,*result_name=NULL;
  U8 *old_result=NULL,*readback=NULL,*status=NULL;
  U8 payload[]="TempleOS USB storage persistence check 2026.\n";
  U8 first_ok[]="USB_WRITE_READ_OK\n";
  U8 persist_ok[]="USB_PERSISTENCE_OK\n";
  U8 persist_fail[]="USB_PERSISTENCE_FAIL\n";
  U8 write_fail[]="USB_WRITE_READ_FAIL\n";

  // Touch only the test stick, never an arbitrary user's removable storage.
  for (i='C';i<='L';i++) {
    if (dv=Let2Drv(i,FALSE)) {
      if (dv->bd && dv->bd->flags&BDF_USB_MSC) {
        marker=MStrPrint("%C:/TEMPLEOS.TEST",i);
        if (FileFind(marker,&de,FUF_JUST_FILES)) {
          Free(de.full_name);
          drv_let=i;
          Free(marker);
          marker=NULL;
          break;
        }
        Free(marker);
        marker=NULL;
      }
    }
  }
  if (!drv_let)
    return;

  filename=MStrPrint("%C:/USBTEST.TXT",drv_let);
  result_name=MStrPrint("%C:/USBTEST.RES",drv_let);
  if (FileFind(result_name,&de,FUF_JUST_FILES)) {
    Free(de.full_name);
    old_result=FileRead(result_name,&size);
    if (old_result && size==sizeof(first_ok)-1 &&
          !MemCmp(old_result,first_ok,sizeof(first_ok)-1)) {
      Free(old_result);
      old_result=NULL;
      readback=FileRead(filename,&size);
      if (readback && size==sizeof(payload)-1 &&
            !MemCmp(readback,payload,sizeof(payload)-1))
        status=persist_ok;
      else
        status=persist_fail;
      Free(readback);
      readback=NULL;
      if (FileWrite(result_name,status,StrLen(status)))
        "USB_QEMU_RESULT:%s",status;
    }
  } else {
    if (FileWrite(filename,payload,sizeof(payload)-1)) {
      readback=FileRead(filename,&size);
      if (readback && size==sizeof(payload)-1 &&
            !MemCmp(readback,payload,sizeof(payload)-1))
        status=first_ok;
      else
        status=write_fail;
      Free(readback);
      readback=NULL;
    } else
      status=write_fail;

    if (FileWrite(result_name,status,StrLen(status)))
      "USB_QEMU_RESULT:%s",status;
  }

  Free(old_result);
  Free(readback);
  Free(filename);
  Free(result_name);
}
