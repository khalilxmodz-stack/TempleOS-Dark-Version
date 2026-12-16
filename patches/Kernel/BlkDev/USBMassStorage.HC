#help_index "USB Mass Storage"

#define USB_MSD_MAX_HC                 8
#define USB_MSD_MAX_DEV                8
#define USB_MSD_MAX_TD                 520
#define USB_MSD_SECTOR_SIZE            512
#define USB_MSD_MAX_XFER               4096

#define UHCI_CMD                       0x00
#define UHCI_STS                       0x02
#define UHCI_INTR                      0x04
#define UHCI_FRNUM                     0x06
#define UHCI_FLBASE                    0x08
#define UHCI_PORT1                     0x10

#define UHCI_CMD_RUN                   0x0001
#define UHCI_CMD_RESET                 0x0002
#define UHCI_CMD_MAX_PACKET            0x0080
#define UHCI_CMD_CONFIGURE             0x0040
#define UHCI_STS_HALTED                0x0020
#define UHCI_STS_W1C                   0x003F

#define UHCI_PORT_CONNECT              0x0001
#define UHCI_PORT_ENABLE               0x0004
#define UHCI_PORT_RESET                0x0200
#define UHCI_PORT_LOW_SPEED            0x0100
#define UHCI_PORT_CHANGE_BITS          0x000A

#define UHCI_LINK_TERM                 0x00000001
#define UHCI_LINK_QH                   0x00000002
#define UHCI_LINK_DEPTH                0x00000004
#define UHCI_TD_ACTIVE                 0x00800000
#define UHCI_TD_RETRY_3                0x18000000
#define UHCI_TD_FATAL                  0x00760000
#define UHCI_TD_ACTLEN_MASK            0x000007FF

#define USB_PID_OUT                    0xE1
#define USB_PID_IN                     0x69
#define USB_PID_SETUP                  0x2D

#define USB_REQ_GET_DESCRIPTOR         6
#define USB_REQ_SET_ADDRESS            5
#define USB_REQ_SET_CONFIGURATION      9
#define USB_REQ_CLEAR_FEATURE          1
#define USB_DESC_DEVICE                1
#define USB_DESC_CONFIGURATION         2

#define USB_MSC_CLASS                  0x08
#define USB_MSC_SUBCLASS_SCSI          0x06
#define USB_MSC_PROTOCOL_BULK_ONLY     0x50

#define USB_MSC_CBW_SIGNATURE          0x43425355
#define USB_MSC_CSW_SIGNATURE          0x53425355
#define USB_SCSI_TEST_UNIT_READY       0x00
#define USB_SCSI_REQUEST_SENSE         0x03
#define USB_SCSI_INQUIRY               0x12
#define USB_SCSI_READ_CAPACITY_10      0x25
#define USB_SCSI_READ_10               0x28
#define USB_SCSI_WRITE_10              0x2A
#define USB_SCSI_SYNCHRONIZE_CACHE_10  0x35

class CUHCITD
{
  U32 link,status,token,buffer;
};

class CUHCIQH
{
  U32 link,element;
};

class CUSBHC
{
  Bool used,port_seen[2];
  U8 *dma_mem,*dma;
  U32 *frame_list;
  CUHCIQH *qh;
  CUHCITD *td;
  U8 *buffer;
  I64 io,bus,dev,fun,next_addr,td_cnt,locked;
  I64 td_len[USB_MSD_MAX_TD];
  U32 td_actual[USB_MSD_MAX_TD];
};

class CUSBMSD
{
  Bool used,ready;
  CUSBHC *hc;
  CBlkDev *bd;
  U8 address,iface,bulk_in,bulk_out,lun,in_toggle,out_toggle;
  U16 ep0_max,bulk_in_max,bulk_out_max;
  I64 max_lba;
  U32 block_size,next_tag;
};

CUSBHC usb_hc[USB_MSD_MAX_HC];
CUSBMSD usb_msd[USB_MSD_MAX_DEV];

U32 USBReadBE32(U8 *p)
{
  return p[0]<<24|p[1]<<16|p[2]<<8|p[3];
}

U32 USBReadLE32(U8 *p)
{
  return p[3]<<24|p[2]<<16|p[1]<<8|p[0];
}

U16 USBReadLE16(U8 *p)
{
  return p[1]<<8|p[0];
}

U0 USBWriteLE32(U8 *p,U32 value)
{
  p[0]=value;
  p[1]=value>>8;
  p[2]=value>>16;
  p[3]=value>>24;
}

U0 USBWriteBE32(U8 *p,U32 value)
{
  p[0]=value>>24;
  p[1]=value>>16;
  p[2]=value>>8;
  p[3]=value;
}

U0 USBWriteBE16(U8 *p,U16 value)
{
  p[0]=value>>8;
  p[1]=value;
}

U0 USBHCQueueReset(CUSBHC *hc)
{
  hc->td_cnt=0;
  MemSet(hc->td,0,USB_MSD_MAX_TD*sizeof(CUHCITD));
  MemSet(hc->td_len,0,sizeof(hc->td_len));
  MemSet(hc->td_actual,0,sizeof(hc->td_actual));
}

Bool USBHCAddTD(CUSBHC *hc,U8 pid,U8 address,U8 endpoint,
                U8 toggle,I64 length,U8 *buffer)
{
  CUHCITD *td;
  I64 i,max_length;
  if (hc->td_cnt>=USB_MSD_MAX_TD || length>1024 || length<0)
    return FALSE;
  i=hc->td_cnt;
  td=&hc->td[i];
  MemSet(td,0,sizeof(CUHCITD));
  max_length=length ? length-1 : 0x7FF;
  td->status=UHCI_TD_ACTIVE|UHCI_TD_RETRY_3;
  td->token=pid|address<<8|endpoint<<15|toggle<<19|max_length<<21;
  td->buffer=(U32)buffer;
  td->link=UHCI_LINK_TERM;
  if (i)
    hc->td[i-1].link=(U32)td|UHCI_LINK_DEPTH;
  hc->td_len[i]=length;
  hc->td_cnt++;
  return TRUE;
}

Bool USBHCQueue(CUSBHC *hc)
{
  I64 i;
  Bool active,done=FALSE;
  F64 timeout;
  U32 status;
  if (!hc->td_cnt)
    return TRUE;

  hc->qh->link=UHCI_LINK_TERM;
  hc->qh->element=(U32)hc->td;
  for (i=0;i<1024;i++)
    hc->frame_list[i]=(U32)hc->qh|UHCI_LINK_QH;

  OutU16(hc->io+UHCI_INTR,0);
  OutU16(hc->io+UHCI_STS,UHCI_STS_W1C);
  OutU16(hc->io+UHCI_FRNUM,0);
  OutU32(hc->io+UHCI_FLBASE,(U32)hc->frame_list);
  OutU16(hc->io+UHCI_CMD,UHCI_CMD_RUN|UHCI_CMD_MAX_PACKET|UHCI_CMD_CONFIGURE);

  timeout=tS+5.0;
  while (!(0<timeout<tS)) {
    active=FALSE;
    for (i=0;i<hc->td_cnt;i++)
      if (hc->td[i].status&UHCI_TD_ACTIVE)
        active=TRUE;
    if (!active) {
      done=TRUE;
      break;
    }
    Yield;
  }

  OutU16(hc->io+UHCI_CMD,0);
  timeout=tS+0.25;
  while (!(0<timeout<tS) && !(InU16(hc->io+UHCI_STS)&UHCI_STS_HALTED))
    Yield;

  if (!done)
    return FALSE;
  for (i=0;i<hc->td_cnt;i++) {
    status=hc->td[i].status;
    if (status&UHCI_TD_FATAL)
      return FALSE;
    if ((status&UHCI_TD_ACTLEN_MASK)==UHCI_TD_ACTLEN_MASK)
      hc->td_actual[i]=0;
    else
      hc->td_actual[i]=(status&UHCI_TD_ACTLEN_MASK)+1;
  }
  return TRUE;
}

Bool USBHCControl(CUSBHC *hc,U8 address,U16 ep0_max,
                  U8 request_type,U8 request,U16 value,U16 index,
                  U16 length,U8 *data)
{
  U8 *setup=hc->buffer;
  U8 *data_buf=hc->buffer+0x100;
  U8 pid,status_pid,toggle;
  I64 offset,chunk;
  if (length>512 || ep0_max<8 || ep0_max>64)
    return FALSE;

  USBHCQueueReset(hc);
  MemSet(hc->buffer,0,USB_MSD_MAX_XFER);
  setup[0]=request_type;
  setup[1]=request;
  setup[2]=value;
  setup[3]=value>>8;
  setup[4]=index;
  setup[5]=index>>8;
  setup[6]=length;
  setup[7]=length>>8;

  if (!USBHCAddTD(hc,USB_PID_SETUP,address,0,0,8,setup))
    return FALSE;

  toggle=1;
  offset=0;
  if (length) {
    pid=request_type&0x80 ? USB_PID_IN : USB_PID_OUT;
    if (pid==USB_PID_OUT && data)
      MemCpy(data_buf,data,length);
    while (offset<length) {
      chunk=MinI64(ep0_max,length-offset);
      if (!USBHCAddTD(hc,pid,address,0,toggle,chunk,data_buf+offset))
        return FALSE;
      toggle^=1;
      offset+=chunk;
    }
  }

  status_pid=request_type&0x80 ? USB_PID_OUT : USB_PID_IN;
  if (!USBHCAddTD(hc,status_pid,address,0,1,0,NULL))
    return FALSE;
  if (!USBHCQueue(hc))
    return FALSE;
  if (length && request_type&0x80 && data)
    MemCpy(data,data_buf,length);
  return TRUE;
}

Bool USBMSDBulk(CUSBMSD *d,Bool direction_in,U8 *data,U32 length)
{
  CUSBHC *hc=d->hc;
  U32 offset=0,actual=0;
  I64 chunk,i;
  U8 toggle,pid,endpoint;
  U16 max_packet;
  if (!length)
    return TRUE;
  if (length>USB_MSD_MAX_XFER)
    return FALSE;

  if (direction_in) {
    pid=USB_PID_IN;
    endpoint=d->bulk_in&0x0F;
    max_packet=d->bulk_in_max;
    toggle=d->in_toggle;
    MemSet(hc->buffer,0,length);
  } else {
    pid=USB_PID_OUT;
    endpoint=d->bulk_out&0x0F;
    max_packet=d->bulk_out_max;
    toggle=d->out_toggle;
    MemCpy(hc->buffer,data,length);
  }
  if (!max_packet || max_packet>64)
    return FALSE;

  USBHCQueueReset(hc);
  while (offset<length) {
    chunk=MinI64(max_packet,length-offset);
    if (!USBHCAddTD(hc,pid,d->address,endpoint,toggle,chunk,
          hc->buffer+offset))
      return FALSE;
    toggle^=1;
    offset+=chunk;
  }
  if (!USBHCQueue(hc))
    return FALSE;

  offset=0;
  for (i=0;i<hc->td_cnt;i++) {
    actual=hc->td_actual[i];
    if (actual!=hc->td_len[i])
      return FALSE;
    offset+=actual;
  }
  if (offset!=length)
    return FALSE;

  if (direction_in) {
    d->in_toggle=toggle;
    MemCpy(data,hc->buffer,length);
  } else
    d->out_toggle=toggle;
  return TRUE;
}

Bool USBMSDReset(CUSBMSD *d)
{
  USBHCControl(d->hc,d->address,d->ep0_max,
        0x21,0xFF,0,d->iface,0,NULL);
  USBHCControl(d->hc,d->address,d->ep0_max,
        0x02,USB_REQ_CLEAR_FEATURE,0,d->bulk_in,0,NULL);
  USBHCControl(d->hc,d->address,d->ep0_max,
        0x02,USB_REQ_CLEAR_FEATURE,0,d->bulk_out,0,NULL);
  d->in_toggle=d->out_toggle=0;
  return TRUE;
}

Bool USBMSDCommand(CUSBMSD *d,U8 *cdb,U8 cdb_len,
                   U32 data_len,Bool data_in,U8 *data,U8 *scsi_status=NULL)
{
  U8 cbw[31],csw[13];
  U32 tag;
  Bool transport_ok=FALSE,okay=FALSE;
  if (cdb_len<1 || cdb_len>16 || data_len>USB_MSD_MAX_XFER)
    return FALSE;

  while (LBts(&d->hc->locked,0))
    Yield;
  MemSet(cbw,0,sizeof(cbw));
  MemSet(csw,0,sizeof(csw));
  if (scsi_status)
    *scsi_status=0xFF;
  tag=++d->next_tag;
  USBWriteLE32(cbw,USB_MSC_CBW_SIGNATURE);
  USBWriteLE32(cbw+4,tag);
  USBWriteLE32(cbw+8,data_len);
  cbw[12]=data_len && data_in ? 0x80 : 0;
  cbw[13]=d->lun;
  cbw[14]=cdb_len;
  MemCpy(cbw+15,cdb,cdb_len);

  if (USBMSDBulk(d,FALSE,cbw,sizeof(cbw)) &&
        (!data_len || USBMSDBulk(d,data_in,data,data_len)) &&
        USBMSDBulk(d,TRUE,csw,sizeof(csw)) &&
        USBReadLE32(csw)==USB_MSC_CSW_SIGNATURE &&
        USBReadLE32(csw+4)==tag)
    transport_ok=TRUE;

  if (transport_ok) {
    if (scsi_status)
      *scsi_status=csw[12];
    if (csw[12]==0 && USBReadLE32(csw+8)==0)
      okay=TRUE;
    else if (csw[12]!=1)
      USBMSDReset(d); // Phase error or malformed residue: recover BOT.
    // A valid CHECK CONDITION (status 1) is followed by REQUEST SENSE.
  } else
    USBMSDReset(d);
  LBtr(&d->hc->locked,0);
  return okay;
}

Bool USBMSDReady(CUSBMSD *d)
{
  U8 cdb[10],info[36],capacity[8],sense[18],scsi_status=0xFF;
  I64 retry;
  if (!d->used)
    return FALSE;

  // Clear Unit Attention / report media readiness before capacity discovery.
  MemSet(cdb,0,sizeof(cdb));
  cdb[0]=USB_SCSI_TEST_UNIT_READY;
  for (retry=0;retry<3;retry++) {
    if (USBMSDCommand(d,cdb,6,0,FALSE,NULL,&scsi_status))
      break;
    if (scsi_status!=1)
      return FALSE;
    MemSet(cdb,0,sizeof(cdb));
    cdb[0]=USB_SCSI_REQUEST_SENSE;
    cdb[4]=sizeof(sense);
    if (!USBMSDCommand(d,cdb,6,sizeof(sense),TRUE,sense))
      return FALSE;
    MemSet(cdb,0,sizeof(cdb));
    cdb[0]=USB_SCSI_TEST_UNIT_READY;
  }
  if (retry==3)
    return FALSE;

  MemSet(cdb,0,sizeof(cdb));
  cdb[0]=USB_SCSI_INQUIRY;
  cdb[4]=sizeof(info);
  if (!USBMSDCommand(d,cdb,6,sizeof(info),TRUE,info))
    return FALSE;

  MemSet(cdb,0,sizeof(cdb));
  cdb[0]=USB_SCSI_READ_CAPACITY_10;
  if (!USBMSDCommand(d,cdb,10,sizeof(capacity),TRUE,capacity))
    return FALSE;

  d->max_lba=USBReadBE32(capacity);
  d->block_size=USBReadBE32(capacity+4);
  if (d->block_size!=USB_MSD_SECTOR_SIZE || d->max_lba<=0)
    return FALSE;
  d->ready=TRUE;
  return TRUE;
}

CUSBMSD *USBMSDForBD(CBlkDev *bd)
{
  I64 i;
  for (i=0;i<USB_MSD_MAX_DEV;i++)
    if (usb_msd[i].used && usb_msd[i].bd==bd)
      return &usb_msd[i];
  return NULL;
}

Bool USBMSDDeviceReady(CBlkDev *bd)
{
  CUSBMSD *d=USBMSDForBD(bd);
  if (!d || !d->ready)
    return FALSE;
  bd->blk_size=USB_MSD_SECTOR_SIZE;
  bd->max_blk=d->max_lba;
  return TRUE;
}

Bool USBMSDRead(CBlkDev *bd,U8 *buffer,I64 blk,I64 cnt)
{
  CUSBMSD *d=USBMSDForBD(bd);
  U8 cdb[10];
  I64 n,done=0,lba;
  if (cnt<=0)
    return TRUE;
  if (!d || !d->ready || blk<0 || blk+cnt-1>d->max_lba)
    return FALSE;
  while (done<cnt) {
    n=MinI64(8,cnt-done);
    lba=blk+done;
    MemSet(cdb,0,sizeof(cdb));
    cdb[0]=USB_SCSI_READ_10;
    USBWriteBE32(cdb+2,lba);
    USBWriteBE16(cdb+7,n);
    if (!USBMSDCommand(d,cdb,10,n*USB_MSD_SECTOR_SIZE,TRUE,
          buffer+(done<<BLK_SIZE_BITS)))
      return FALSE;
    done+=n;
  }
  return TRUE;
}

Bool USBMSDWrite(CBlkDev *bd,U8 *buffer,I64 blk,I64 cnt)
{
  CUSBMSD *d=USBMSDForBD(bd);
  U8 cdb[10];
  I64 n,done=0,lba;
  if (cnt<=0)
    return TRUE;
  if (!d || !d->ready || blk<0 || blk+cnt-1>d->max_lba)
    return FALSE;
  while (done<cnt) {
    n=MinI64(8,cnt-done);
    lba=blk+done;
    MemSet(cdb,0,sizeof(cdb));
    cdb[0]=USB_SCSI_WRITE_10;
    USBWriteBE32(cdb+2,lba);
    USBWriteBE16(cdb+7,n);
    if (!USBMSDCommand(d,cdb,10,n*USB_MSD_SECTOR_SIZE,FALSE,
          buffer+(done<<BLK_SIZE_BITS)))
      return FALSE;
    done+=n;
  }

  MemSet(cdb,0,sizeof(cdb));
  cdb[0]=USB_SCSI_SYNCHRONIZE_CACHE_10;
  return USBMSDCommand(d,cdb,10,0,FALSE,NULL);
}

U0 USBMSDDetach(CBlkDev *bd)
{
  CUSBMSD *d=USBMSDForBD(bd);
  if (d)
    d->bd=NULL;
}

Bool USBHCPortReset(CUSBHC *hc,I64 port_num)
{
  I64 port=hc->io+UHCI_PORT1+port_num*2;
  U16 status=InU16(port);
  if (!(status&UHCI_PORT_CONNECT))
    return FALSE;
  // Write only writable port controls and W1C change bits; reserved readback bits must stay zero.
  OutU16(port,UHCI_PORT_RESET|UHCI_PORT_CHANGE_BITS);
  Sleep(50);
  OutU16(port,UHCI_PORT_CHANGE_BITS);
  Sleep(10);
  OutU16(port,UHCI_PORT_ENABLE|UHCI_PORT_CHANGE_BITS);
  Sleep(10);
  status=InU16(port);
  return status&UHCI_PORT_CONNECT && status&UHCI_PORT_ENABLE &&
        !(status&UHCI_PORT_LOW_SPEED);
}

Bool USBHCInit(CUSBHC *hc,I64 location)
{
  U32 bar;
  U16 command;
  hc->bus=location>>16&0xFF;
  hc->dev=location>>8&0xFF;
  hc->fun=location&7;
  bar=PCIReadU32(hc->bus,hc->dev,hc->fun,0x20);
  if (!(bar&1))
    return FALSE;
  hc->io=bar&0xFFFFFFF0;
  if (!hc->io)
    return FALSE;

  command=PCIReadU16(hc->bus,hc->dev,hc->fun,0x04);
  PCIWriteU16(hc->bus,hc->dev,hc->fun,0x04,command|5);

  // TempleOS memory pages are 512 bytes. Allocate enough pages for a
  // page-aligned 4 KiB frame list plus queue/TD storage and a 4 KiB data buffer.
  hc->dma_mem=MemPagAlloc(64);
  if (!hc->dma_mem)
    return FALSE;
  if ((U64)hc->dma_mem>=0x100000000) {
    MemPagFree(hc->dma_mem(CMemBlk *));
    hc->dma_mem=NULL;
    return FALSE;
  }

  // Keep the MemPagAlloc CMemBlk header intact and align the DMA region to 4 KiB.
  hc->dma=(hc->dma_mem+sizeof(CMemBlk)+0xFFF)&~0xFFF;
  hc->frame_list=hc->dma;
  hc->qh=hc->dma+0x1000;
  hc->td=hc->dma+0x1010;
  hc->buffer=hc->dma+0x4000;
  if ((U32)hc->dma&0xFFF || ((U32)hc->frame_list&0xFFF) ||
        ((U32)hc->qh&0xF) || ((U32)hc->td&0xF) ||
        (U32)(hc->buffer+USB_MSD_MAX_XFER)>(U32)(hc->dma_mem+64*512)) {
    MemPagFree(hc->dma_mem(CMemBlk *));
    hc->dma_mem=NULL;
    hc->dma=NULL;
    return FALSE;
  }

  OutU16(hc->io+UHCI_CMD,UHCI_CMD_RESET);
  Sleep(10);
  OutU16(hc->io+UHCI_CMD,0);
  OutU16(hc->io+UHCI_INTR,0);
  OutU16(hc->io+UHCI_STS,UHCI_STS_W1C);
  hc->next_addr=1;
  hc->used=TRUE;
  return TRUE;
}

Bool USBMSDEnumerate(CUSBHC *hc,I64 port_num)
{
  U8 first[8],device[18],config[512],lun_buf[1];
  U8 address,config_value,iface=0,bulk_in=0,bulk_out=0;
  U16 ep0_max=8,bulk_in_max=0,bulk_out_max=0,total_length;
  I64 i,pos,len,type,chosen_iface=-1;
  CUSBMSD *d=NULL;

  if (!USBHCControl(hc,0,8,0x80,USB_REQ_GET_DESCRIPTOR,
        USB_DESC_DEVICE<<8,0,sizeof(first),first))
    return FALSE;
  if (!(first[7]==8 || first[7]==16 || first[7]==32 || first[7]==64))
    return FALSE;

  address=hc->next_addr++;
  if (!address || address>127)
    return FALSE;
  if (!USBHCControl(hc,0,8,0x00,USB_REQ_SET_ADDRESS,
        address,0,0,NULL))
    return FALSE;
  Sleep(10);

  if (!USBHCControl(hc,address,first[7],0x80,USB_REQ_GET_DESCRIPTOR,
        USB_DESC_DEVICE<<8,0,sizeof(device),device))
    return FALSE;
  ep0_max=device[7];
  if (!ep0_max || ep0_max>64)
    return FALSE;

  if (!USBHCControl(hc,address,ep0_max,0x80,USB_REQ_GET_DESCRIPTOR,
        USB_DESC_CONFIGURATION<<8,0,9,config))
    return FALSE;
  total_length=USBReadLE16(config+2);
  if (total_length<9 || total_length>sizeof(config))
    return FALSE;
  if (!USBHCControl(hc,address,ep0_max,0x80,USB_REQ_GET_DESCRIPTOR,
        USB_DESC_CONFIGURATION<<8,0,total_length,config))
    return FALSE;
  config_value=config[5];

  pos=0;
  while (pos+2<=total_length) {
    len=config[pos];
    type=config[pos+1];
    if (len<2 || pos+len>total_length)
      break;
    if (type==4 && len>=9) {
      if (config[pos+3]==0 && config[pos+5]==USB_MSC_CLASS &&
            config[pos+6]==USB_MSC_SUBCLASS_SCSI &&
            config[pos+7]==USB_MSC_PROTOCOL_BULK_ONLY) {
        chosen_iface=config[pos+2];
        iface=config[pos+2];
        bulk_in=bulk_out=0;
        bulk_in_max=bulk_out_max=0;
      } else if (chosen_iface>=0)
        chosen_iface=-1;
    } else if (type==5 && len>=7 && chosen_iface>=0 &&
          (config[pos+3]&3)==2) {
      if (config[pos+2]&0x80) {
        bulk_in=config[pos+2];
        bulk_in_max=USBReadLE16(config+pos+4)&0x7FF;
      } else {
        bulk_out=config[pos+2];
        bulk_out_max=USBReadLE16(config+pos+4)&0x7FF;
      }
    }
    pos+=len;
  }
  if (!bulk_in || !bulk_out || !bulk_in_max || !bulk_out_max ||
        bulk_in_max>64 || bulk_out_max>64)
    return FALSE;

  if (!USBHCControl(hc,address,ep0_max,0x00,USB_REQ_SET_CONFIGURATION,
        config_value,0,0,NULL))
    return FALSE;

  for (i=0;i<USB_MSD_MAX_DEV;i++)
    if (!usb_msd[i].used) {
      d=&usb_msd[i];
      break;
    }
  if (!d)
    return FALSE;
  MemSet(d,0,sizeof(CUSBMSD));
  d->used=TRUE;
  d->hc=hc;
  d->address=address;
  d->iface=iface;
  d->bulk_in=bulk_in;
  d->bulk_out=bulk_out;
  d->ep0_max=ep0_max;
  d->bulk_in_max=bulk_in_max;
  d->bulk_out_max=bulk_out_max;

  if (USBHCControl(hc,address,ep0_max,0xA1,0xFE,0,iface,1,lun_buf))
    d->lun=lun_buf[0];
  else
    d->lun=0;

  if (!USBMSDReady(d)) {
    d->used=FALSE;
    return FALSE;
  }

  for (i='C';i<='L';i++)
    if (blkdev.drvs[i-'A'].dv_signature!=DRV_SIGNATURE_VAL) {
      CBlkDev *bd=BlkDevNextFreeSlot(i,BDT_ATA);
      bd->flags|=BDF_USB_MSC|BDF_REMOVABLE;
      bd->unit=address;
      bd->max_blk=d->max_lba;
      bd->blk_size=USB_MSD_SECTOR_SIZE;
      d->bd=bd;
      if (BlkDevAdd(bd,I64_MIN,FALSE,FALSE)) {
        "%c: USB mass-storage device mounted (%d sectors).\n",
              i,d->max_lba+1;
        return TRUE;
      }
      d->bd=NULL;
      break;
    }
  d->used=FALSE;
  return FALSE;
}

U0 USBMassStorageInit()
{
  I64 location,n=0,port,controllers=0,devices=0;
  CUSBHC *hc;
  while (n<USB_MSD_MAX_HC &&
        (location=PCIClassFind(0x0C0300,n))>=0) {
    hc=&usb_hc[controllers];
    if (!hc->used && !USBHCInit(hc,location)) {
      n++;
      continue;
    }
    controllers++;
    for (port=0;port<2;port++)
      if (!hc->port_seen[port] && USBHCPortReset(hc,port)) {
        hc->port_seen[port]=TRUE;
        if (USBMSDEnumerate(hc,port))
          devices++;
      }
    n++;
  }
  if (devices)
    "%d USB mass-storage device(s) detected.\n",devices;
}

public U0 USBScan()
{//Run after attaching a supported USB flash drive to an unused UHCI root port.
  USBMassStorageInit;
}
