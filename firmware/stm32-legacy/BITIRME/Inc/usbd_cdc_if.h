#ifndef __USBD_CDC_IF_H
#define __USBD_CDC_IF_H

#ifdef __cplusplus
extern "C" {
#endif

#include "usbd_cdc.h"

extern USBD_CDC_ItfTypeDef USBD_CDC_fops;

uint8_t CDC_Transmit_Frame(uint8_t *buf, uint16_t len, uint32_t timeout_ms);
uint8_t CDC_ConsumeStartRequest(void);
uint8_t CDC_ConsumeCommandRequest(void);

#ifdef __cplusplus
}
#endif

#endif
