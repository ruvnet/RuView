/* SYNTHETIC: exercise the production ping configuration with a fake AP. */
#include "esp_netif.h"
#include "ping/ping_sock.h"
#include <assert.h>

static esp_ping_config_t observed;
static unsigned sessions, starts;
static esp_netif_t *test_netif(const char *key)
{
    assert(strcmp(key, "WIFI_STA_DEF") == 0);
    return (esp_netif_t *)&observed;
}
static esp_err_t test_ip(esp_netif_t *netif, esp_netif_ip_info_t *ip)
{
    assert(netif != NULL);
    ip->gw.addr = 0x0101a8c0;
    return ESP_OK;
}
static esp_err_t test_session(const esp_ping_config_t *config,
                             const esp_ping_callbacks_t *callbacks,
                             esp_ping_handle_t *handle)
{
    assert(callbacks->on_ping_timeout != NULL);
    observed = *config;
    sessions++;
    *handle = &observed;
    return ESP_OK;
}
static esp_err_t test_start(esp_ping_handle_t handle)
{
    assert(handle == &observed);
    starts++;
    return ESP_OK;
}
#define esp_netif_get_handle_from_ifkey test_netif
#define esp_netif_get_ip_info test_ip
#define esp_ping_new_session test_session
#define esp_ping_start test_start
#include "esp_wifi.h"
static unsigned promiscuous_calls;
static unsigned capture_mask;
static bool csi_enabled;

static esp_err_t record_filter(const wifi_promiscuous_filter_t *filter)
{
    promiscuous_calls++;
    capture_mask = filter->filter_mask;
    return ESP_OK;
}

#define esp_wifi_set_promiscuous(enabled) (++promiscuous_calls, ESP_OK)
#define esp_wifi_set_promiscuous_rx_cb(cb) ((void)(cb), ++promiscuous_calls, ESP_OK)
#define esp_wifi_set_promiscuous_filter(filter) record_filter(filter)
#define esp_wifi_set_csi(enabled) (csi_enabled = (enabled), ESP_OK)
#include "../main/csi_collector.c"

nvs_config_t g_nvs_config;

/* The registered CSI callback is linked but never invoked in this test. */
uint64_t c6_sync_espnow_get_epoch_us(void) { return 0; }
int64_t c6_sync_espnow_get_offset_us_smoothed(void) { return 0; }
bool c6_sync_espnow_is_leader(void) { return false; }
int stream_sender_send_priority(const uint8_t *data, size_t len)
{
    (void)data;
    (void)len;
    return 0;
}
bool edge_enqueue_csi(const uint8_t *iq_data, uint16_t iq_len, int8_t rssi, uint8_t channel)
{
    (void)iq_data;
    (void)iq_len;
    (void)rssi;
    (void)channel;
    return false;
}

int main(void)
{
    g_nvs_config.filter_mac_set = 1;
    csi_collector_set_node_id(1);
    csi_collector_init();
    csi_collector_enable_data_capture();
    assert(promiscuous_calls == 0);
    assert(csi_enabled);
    assert(sessions == 1 && starts == 1);
    assert(observed.interval_ms == CSI_SELF_PING_INTERVAL_MS);
    assert(observed.timeout_ms == observed.interval_ms);
    assert(observed.count == ESP_PING_COUNT_INFINITE);

    g_nvs_config.filter_mac_set = 0;
    csi_collector_set_node_id(1);
    csi_collector_init();
    assert(promiscuous_calls == 3);
    assert(capture_mask == WIFI_PROMIS_FILTER_MASK_MGMT);
    csi_collector_enable_data_capture();
    assert(capture_mask == (WIFI_PROMIS_FILTER_MASK_MGMT | WIFI_PROMIS_FILTER_MASK_DATA));
    csi_start_self_ping();
    assert(sessions == 1 && starts == 1);
    puts("PASS: MAC-filtered capture, unfiltered DATA upgrade and self-ping timing");
    return 0;
}
