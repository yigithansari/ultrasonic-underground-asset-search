#include "main.h"

extern USBD_HandleTypeDef USBD_Device;

static uint8_t UserRxBufferFS[CDC_DATA_FS_OUT_PACKET_SIZE];
static volatile uint8_t cdc_tx_done = 1U;
static volatile uint8_t cdc_command_request = 0U;

static int8_t CDC_Init_FS(void);
static int8_t CDC_DeInit_FS(void);
static int8_t CDC_Control_FS(uint8_t cmd, uint8_t* pbuf, uint16_t length);
static int8_t CDC_Receive_FS(uint8_t* pbuf, uint32_t *Len);
static int8_t CDC_TransmitCplt_FS(uint8_t *pbuf, uint32_t *Len, uint8_t epnum);

USBD_CDC_ItfTypeDef USBD_CDC_fops =
{
  CDC_Init_FS,
  CDC_DeInit_FS,
  CDC_Control_FS,
  CDC_Receive_FS,
  CDC_TransmitCplt_FS
};

static int8_t CDC_Init_FS(void)
{
  USBD_CDC_SetTxBuffer(&USBD_Device, NULL, 0U);
  USBD_CDC_SetRxBuffer(&USBD_Device, UserRxBufferFS);
  return (USBD_OK);
}

static int8_t CDC_DeInit_FS(void)
{
  return (USBD_OK);
}

static int8_t CDC_Control_FS(uint8_t cmd, uint8_t* pbuf, uint16_t length)
{
  (void)cmd;
  (void)pbuf;
  (void)length;
  return (USBD_OK);
}

static int8_t CDC_Receive_FS(uint8_t* Buf, uint32_t *Len)
{
  for (uint32_t i = 0U; i < *Len; i++)
  {
    if ((Buf[i] == 's') || (Buf[i] == 'S') ||
        (Buf[i] == 'p') || (Buf[i] == 'P') ||
        (Buf[i] == 'c') || (Buf[i] == 'C') ||
        (Buf[i] == 'b') || (Buf[i] == 'B') ||
        (Buf[i] == 'l') || (Buf[i] == 'L') ||
        (Buf[i] == 'h') || (Buf[i] == 'H') ||
        (Buf[i] == '2') || (Buf[i] == '3') || (Buf[i] == '5'))
    {
      cdc_command_request = Buf[i];
    }
  }

  USBD_CDC_SetRxBuffer(&USBD_Device, UserRxBufferFS);
  USBD_CDC_ReceivePacket(&USBD_Device);
  return (USBD_OK);
}

static int8_t CDC_TransmitCplt_FS(uint8_t *Buf, uint32_t *Len, uint8_t epnum)
{
  (void)Buf;
  (void)Len;
  (void)epnum;
  cdc_tx_done = 1U;
  return (USBD_OK);
}

uint8_t CDC_Transmit_Frame(uint8_t *buf, uint16_t len, uint32_t timeout_ms)
{
  uint16_t offset = 0U;

  if (USBD_Device.dev_state != USBD_STATE_CONFIGURED)
  {
    return USBD_FAIL;
  }

  while (offset < len)
  {
    uint32_t start = HAL_GetTick();
    uint16_t chunk_len = len - offset;
    if (chunk_len > CDC_DATA_FS_IN_PACKET_SIZE)
    {
      chunk_len = CDC_DATA_FS_IN_PACKET_SIZE;
    }

    while (cdc_tx_done == 0U)
    {
      if ((HAL_GetTick() - start) >= timeout_ms)
      {
        return USBD_BUSY;
      }
    }

    cdc_tx_done = 0U;
    USBD_CDC_SetTxBuffer(&USBD_Device, &buf[offset], chunk_len);
    if (USBD_CDC_TransmitPacket(&USBD_Device) != USBD_OK)
    {
      cdc_tx_done = 1U;
      return USBD_FAIL;
    }

    start = HAL_GetTick();
    while (cdc_tx_done == 0U)
    {
      if ((HAL_GetTick() - start) >= timeout_ms)
      {
        return USBD_BUSY;
      }
    }

    offset += chunk_len;
  }

  return USBD_OK;
}

uint8_t CDC_ConsumeStartRequest(void)
{
  uint8_t command = CDC_ConsumeCommandRequest();
  if ((command == 's') || (command == 'S'))
  {
    return 1U;
  }

  return 0U;
}

uint8_t CDC_ConsumeCommandRequest(void)
{
  uint8_t command = cdc_command_request;

  if (command == 0U)
  {
    return 0U;
  }

  cdc_command_request = 0U;
  return command;
}
