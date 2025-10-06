#!/usr/bin/python3 -i
#
# Copyright (c) 2026 The Khronos Group Inc.
# Copyright (c) 2026 Valve Corporation
# Copyright (c) 2026 LunarG, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# Author: Charles Giessen <charles@lunarg.com>

from vulkan_object import VulkanObject, Version

ADD_INST_CMDS = ['vkCreateInstance',
                 'vkEnumerateInstanceExtensionProperties',
                 'vkEnumerateInstanceLayerProperties',
                 'vkEnumerateInstanceVersion']

DISPATCHABLE_TYPES = ['VkInstance', 'VkPhysicalDevice', 'VkDevice', 'VkQueue', 'VkCommandBuffer']

AVOID_EXT_NAMES = ['VK_EXT_debug_report']

AVOID_CMD_NAMES = ['vkCreateDebugUtilsMessengerEXT',
                   'vkDestroyDebugUtilsMessengerEXT',
                   'vkSubmitDebugUtilsMessageEXT']

# List of extensions that extend VK_KHR_surface as well as VK_KHR_surface itself
def get_surface_ext_names(vk: VulkanObject):
    exts = ['VK_KHR_surface']
    for ext_name, ext in vk.extensions.items():
        if ext.depends is not None and 'VK_KHR_surface' in ext.depends and ext.instance:
            exts.append(ext_name)
    # unsupported by the loader at the current time
    exts.remove('VK_OHOS_surface')
    return exts

# List of extensions in WSI that the loader exports
def get_exported_wsi_ext_names(vk: VulkanObject):
    exts = get_surface_ext_names(vk)
    exts.extend(['VK_KHR_swapchain', 'VK_KHR_display_swapchain', 'VK_KHR_get_display_properties2'])
    return exts

# This class is a container for any source code, data, or other behavior that is necessary to
# customize the generator script for a specific target API variant (e.g. Vulkan SC). As such,
# all of these API-specific interfaces and their use in the generator script are part of the
# contract between this repository and its downstream users. Changing or removing any of these
# interfaces or their use in the generator script will have downstream effects and thus
# should be avoided unless absolutely necessary.
class APISpecific:
    @staticmethod
    def getApiVersionDisplayName(targetApiName: str, name: str) -> str:
        match targetApiName:
            case 'vulkan':
                api_name = 'Vulkan'

        version_number = name[name.find('_VERSION_') + len('_VERSION_'):].replace('_', '.')
        return f'{api_name} {version_number}'

    @staticmethod
    def getFirstVersionName(targetApiName: str) -> str:
        match targetApiName:
            case 'vulkan':
                return 'VK_VERSION_1_0'

    # This handles the dependency across versions of APIs, even across API variants
    # (e.g. maps VK_VERSION_1_2 to VKSC_VERSION_1_0 for Vulkan SC).
    # This handles the lack of proper support for the "depends" attribute of <feature> tags in the XML.
    @staticmethod
    def getEffectiveVersionName(targetApiName: str, version: Version) -> str:
        if version is None:
            return APISpecific.getFirstVersionName(targetApiName)

        match targetApiName:
            case 'vulkan':
                return version.name

def DescribeBlock(targetApiName, command, current_block, out, custom_commands_string = ' commands', indent = '    '):
    effective_version_name = APISpecific.getEffectiveVersionName(targetApiName, command.version)
    if command.extensions != current_block and effective_version_name != current_block:
        if effective_version_name and len(command.extensions) == 0:
            # Entry points that have an effective version in the target API
            api_version_display_name = APISpecific.getApiVersionDisplayName(targetApiName, effective_version_name)
            out.append(f"\n{indent}// ---- Core {api_version_display_name}{custom_commands_string}\n")
            return effective_version_name
        else:
            # don't repeat unless the first extension is different (while rest can vary)
            if not isinstance(current_block, list) or current_block[0] != command.extensions[0]:
                out.append(f"\n{indent}// ---- {command.extensions[0] if len(command.extensions) > 0 else ''} extension{custom_commands_string}\n")
            return command.extensions
    else:
        return current_block

class PlatformGuardHelper():
    """Used to elide platform guards together, so redundant #endif then #ifdefs are removed
    Note - be sure to call add_guard(None) when done to add a trailing #endif when needed
    """
    def __init__(self):
        self.current_guard = None

    def add_guard(self, out, guard):
        if self.current_guard != guard and self.current_guard is not None:
            out.append(f'#endif  // {self.current_guard}\n')
        if self.current_guard != guard and guard is not None:
            out.append(f'#if defined({guard})\n')
        self.current_guard = guard
