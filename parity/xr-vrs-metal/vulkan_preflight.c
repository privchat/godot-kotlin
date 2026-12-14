// Device discovery only. Even a supported attachment still requires a rendered Godot test.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan.h>

static int inspect(VkPhysicalDevice device) {
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(device, &props);
    uint32_t n = 0;
    if (vkEnumerateDeviceExtensionProperties(device, NULL, &n, NULL) != VK_SUCCESS) return 1;
    VkExtensionProperties *list = calloc(n, sizeof(*list));
    if (n && (!list || vkEnumerateDeviceExtensionProperties(device, NULL, &n, list) != VK_SUCCESS)) {
        free(list);
        return 1;
    }
    int fsr = 0, fdm = 0;
    for (uint32_t i = 0; i < n; ++i) {
        fsr |= !strcmp(list[i].extensionName, VK_KHR_FRAGMENT_SHADING_RATE_EXTENSION_NAME);
        fdm |= !strcmp(list[i].extensionName, VK_EXT_FRAGMENT_DENSITY_MAP_EXTENSION_NAME);
    }
    free(list);
    VkFormatProperties r8, rg8;
    vkGetPhysicalDeviceFormatProperties(device, VK_FORMAT_R8_UINT, &r8);
    vkGetPhysicalDeviceFormatProperties(device, VK_FORMAT_R8G8_UNORM, &rg8);
    printf("device=%s fsr_extension=%d fdm_extension=%d r8_attachment=%d rg8_attachment=%d\n",
        props.deviceName, fsr, fdm,
        !!(r8.optimalTilingFeatures & VK_FORMAT_FEATURE_FRAGMENT_SHADING_RATE_ATTACHMENT_BIT_KHR),
        !!(rg8.optimalTilingFeatures & VK_FORMAT_FEATURE_FRAGMENT_DENSITY_MAP_BIT_EXT));
    return 0;
}

int main(void) {
    const char *ext = VK_KHR_PORTABILITY_ENUMERATION_EXTENSION_NAME;
    VkInstanceCreateInfo info = {
        .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
        .flags = VK_INSTANCE_CREATE_ENUMERATE_PORTABILITY_BIT_KHR,
        .enabledExtensionCount = 1, .ppEnabledExtensionNames = &ext,
    };
    VkInstance instance;
    VkResult status = vkCreateInstance(&info, NULL, &instance);
    printf("vkCreateInstance=%d portability=true\n", status);
    if (status != VK_SUCCESS) return status == VK_ERROR_INCOMPATIBLE_DRIVER ? 77 : 1;
    uint32_t n = 0;
    status = vkEnumeratePhysicalDevices(instance, &n, NULL);
    printf("vkEnumeratePhysicalDevices=%d count=%u\n", status, n);
    int rc = status == VK_SUCCESS ? (n ? 0 : 77) : 1;
    if (!rc) {
        VkPhysicalDevice *devices = calloc(n, sizeof(*devices));
        if (!devices || vkEnumeratePhysicalDevices(instance, &n, devices) != VK_SUCCESS) rc = 1;
        else for (uint32_t i = 0; i < n; ++i) rc |= inspect(devices[i]);
        free(devices);
    }
    vkDestroyInstance(instance, NULL);
    return rc;
}
