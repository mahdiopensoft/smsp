<template>
  <div>
    <!-- Stats Cards Row -->
    <v-row class="flex-grow-0 flex-shrink-0 mt-1 mb-0" dense>
      <v-col
        v-for="(metric, idx) in metricCards"
        :key="idx"
        cols="12"
        sm="6"
        md="3"
      >
        <v-card class="premium-stat-card" elevation="0">
          <v-card-text class="pa-4 pa-md-5 d-flex align-center relative-z">
            <div
              class="stat-icon-wrapper me-3"
              :class="'border-' + metric.themeColor"
            >
              <div
                class="icon-inner-bg"
                :class="'bg-' + metric.themeColor + '-faint'"
              ></div>
              <v-icon
                :size="$vuetify?.display?.xs ? 20 : 24"
                :color="metric.themeColor"
                class="relative-z"
                >{{ metric.icon }}</v-icon
              >
            </div>
            <div class="flex-grow-1">
              <div
                class="text-subtitle-2 font-weight-bold label-stat-pro mb-1"
              >
                {{ metric.label }}
              </div>
              <div v-if="loading?.groups" class="skeleton-bone" style="width: 60px; height: 24px; border-radius: 6px"></div>
              <div
                v-else
                class="text-h6 font-weight-black value-stat-pro"
                :class="'text-' + metric.themeColor"
              >
                {{ metric.value }}
                <span
                  v-if="metric.suffix"
                  class="text-body-2 font-weight-bold opacity-40"
                  >{{ metric.suffix }}</span
                >
              </div>
            </div>

            <!-- Sync button for totalScreens -->
            <div
              v-if="metric.key === 'totalScreens'"
              class="d-flex align-center"
            >
              <v-btn
                variant="tonal"
                size="x-small"
                color="primary"
                icon
                @click="syncAllNewScreens"
                :disabled="loading?.groups && !loading?.sync_screen"
                :loading="loading?.sync_screen"
                class="sync-pulse-btn"
              >
                <v-icon icon="mdi-sync" size="16"></v-icon>
                <v-tooltip activator="parent" location="top">{{
                  $t("syncNewScreens")
                }}</v-tooltip>
              </v-btn>
            </div>

            <div
              class="side-accent"
              :class="'bg-' + metric.themeColor"
            ></div>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>

    <div class="py-3"></div>

    <!-- Pipelines Section -->
    <v-card elevation="0" class="border rounded-lg overflow-hidden">
      <!-- Section Header -->
      <div
        class="px-4 px-md-5 py-3 py-md-4 border-b d-flex flex-column flex-md-row align-start align-md-center justify-space-between ga-4 bg-surface"
      >
        <div class="d-flex align-center">
          <div
            class="rounded-pill me-4"
            style="width: 4px; height: 32px; background-color: rgb(var(--v-theme-primary));"
          ></div>
          <div>
            <h2 class="text-h6 font-weight-bold mb-0" style="color: rgb(var(--v-theme-on-surface)); letter-spacing: -0.2px;">
              {{ $t("activePipelinesTitle") }}
            </h2>
            <p
              class="text-caption font-weight-medium mb-0 opacity-60 d-none d-sm-block mt-n1"
            >
              {{
                sync_groups?.length !== 1
                  ? $t("pipelinesActive", { count: sync_groups?.length })
                  : $t("pipelineActive", { count: sync_groups?.length })
              }}
            </p>
          </div>
        </div>

        <div class="d-flex align-center ga-3 flex-wrap w-100 w-md-auto justify-start justify-md-end">
          <!-- Search -->
          <div class="sync-search-responsive d-flex align-center px-3 mt-1 rounded-lg border" style="height: 40px; background-color: rgba(var(--v-theme-on-surface), 0.02); border-color: rgba(var(--v-theme-on-surface), 0.1) !important;">
            <v-icon size="18" class="opacity-50 me-2">mdi-magnify</v-icon>
            <input 
              v-model="searchInput" 
              type="text" 
              :placeholder="$t('searchPlaceholder')"
              class="flex-grow-1 text-body-2"
              style="outline: none; background: transparent; color: rgb(var(--v-theme-on-surface)); width: 100%;"
              @keyup.enter="handleSearch"
            >
            <div v-if="loading?.groups" class="d-flex align-center ms-2">
               <v-progress-circular indeterminate size="16" width="2" color="primary"></v-progress-circular>
            </div>
            <v-icon
              v-else-if="searchInput"
              size="18"
              class="cursor-pointer ms-2 opacity-50"
              style="transition: opacity 0.2s;"
              onmouseover="this.style.opacity=1"
              onmouseout="this.style.opacity=0.5"
              @click="handleClearSearch"
            >mdi-close</v-icon>
            <v-icon v-else size="16" class="ms-2 opacity-30">mdi-keyboard-return</v-icon>
            <v-tooltip activator="parent" location="top">{{ $t("pressEnterToSearch") }}</v-tooltip>
          </div>

          <!-- New Pipeline Button -->
          <custom-btn
            type="create"
            :label="$t('newPipeline')"
            icon="mdi-plus"
            style="height: 40px !important;"
            :click="() => { showAddGroup = true; group_data = {}; }"
          />
        </div>
      </div>

      <!-- Pipelines Content -->
      <div class="pa-3 pa-sm-4 pa-md-5">
        <v-row>
          <!-- Skeleton Loading State -->
          <template v-if="loading?.groups">
            <v-col
              v-for="n in 3"
              :key="'skel-group-' + n"
              cols="12"
              md="4"
            >
              <v-card elevation="0" class="border rounded-lg overflow-hidden">
                <div class="px-3 py-3 border-b d-flex align-center">
                  <div class="skeleton-bone flex-shrink-0" style="width: 36px; height: 36px; border-radius: 8px; margin-inline-end: 10px"></div>
                  <div class="flex-grow-1">
                    <div class="skeleton-bone" style="width: 55%; height: 13px; margin-bottom: 6px"></div>
                    <div class="skeleton-bone" style="width: 35%; height: 9px"></div>
                  </div>
                </div>
                <div class="px-3 py-3 d-flex flex-column" style="gap: 7px">
                  <div v-for="s in 3" :key="s" class="skeleton-bone" style="width: 100%; height: 42px; border-radius: 10px"></div>
                </div>
                <div class="px-3 py-2 border-t d-flex justify-end ga-2">
                  <div class="skeleton-bone" style="width: 95px; height: 30px; border-radius: 8px"></div>
                  <div class="skeleton-bone" style="width: 105px; height: 30px; border-radius: 8px"></div>
                </div>
              </v-card>
            </v-col>
          </template>

          <!-- Pipeline Cards -->
          <v-col
            v-else
            v-for="(group, gIdx) in filteredGroups"
            :key="group?.id"
            cols="12"
            md="4"
          >
            <v-card elevation="0" class="h-100 overflow-hidden d-flex flex-column pipeline-card">
              <!-- Pipeline Header -->
              <div class="px-3 py-2 border-b d-flex align-center">
                
                <!-- Group Icon -->
                <div class="d-inline-flex align-center justify-center rounded-lg me-2 flex-shrink-0" style="width: 32px; height: 32px; background-color: rgba(var(--v-theme-primary), 0.1);">
                  <v-icon color="primary" size="16">mdi-monitor-multiple</v-icon>
                </div>
                
                <!-- Title & Badge -->
                <div class="flex-grow-1 overflow-hidden me-1">
                  <div class="d-flex align-center ga-2">
                    <h3 class="text-body-2 font-weight-bold text-truncate mb-0">
                      {{ group?.name_ar }}
                    </h3>
                    <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold flex-shrink-0" style="height: 18px; font-size: 9px; padding: 0 6px;">
                      <span class="d-none d-sm-inline">
                        {{ group?.screens?.length !== 1 ? $t("screensCount", { count: group?.screens?.length }) : $t("screenCount", { count: group?.screens?.length }) }}
                      </span>
                      <span class="d-inline d-sm-none">
                        {{ group?.screens?.length || 0 }}
                      </span>
                    </v-chip>
                  </div>
                </div>

                <!-- Actions Toolbar -->
                <div class="d-flex align-center ga-1 flex-shrink-0">
                  
                  <!-- Toggle Compact -->
                  <v-btn
                    icon
                    variant="text"
                    size="x-small"
                    color="medium-emphasis"
                    class="d-none d-sm-flex"
                    @click="toggleCompact(group?.id)"
                  >
                    <v-icon :icon="!isCompact(group?.id) ? 'mdi-view-headline' : 'mdi-view-sequential'" size="16"></v-icon>
                    <v-tooltip activator="parent" location="top">{{ $t("toggleCompact") }}</v-tooltip>
                  </v-btn>

                  <!-- Add Screens -->
                  <v-btn
                    variant="tonal"
                    color="primary"
                    size="small"
                    class="rounded font-weight-bold px-2 ms-1"
                    style="font-size: 11px; letter-spacing: 0px; text-transform: none;"
                    @click="showBulkScreenDialog(group)"
                  >
                    <v-icon icon="mdi-plus" start size="14"></v-icon>
                    {{ $t("add") }}
                  </v-btn>

                  <!-- More Options Menu -->
                  <v-menu location="bottom end" :close-on-content-click="true" transition="scale-transition">
                    <template v-slot:activator="{ props }">
                      <v-btn
                        icon
                        variant="text"
                        size="x-small"
                        color="medium-emphasis"
                        v-bind="props"
                      >
                        <v-icon icon="mdi-dots-vertical" size="18"></v-icon>
                      </v-btn>
                    </template>
                    <v-list class="pa-1 rounded-lg elevation-2 custom-dropdown-menu" elevation="0" bg-color="surface">
                      <v-list-item
                        prepend-icon="mdi-cloud-upload-outline"
                        :title="$t('uploadAllSeq')"
                        :disabled="isGrroupEmpty(group, 'push')"
                        @click="confirmAndRunGroupSequence(group, 'push')"
                        class="mb-1 rounded-lg custom-menu-item"
                        color="primary"
                      ></v-list-item>
                      <v-list-item
                        prepend-icon="mdi-cloud-download-outline"
                        :title="$t('downloadAllSeq')"
                        :disabled="isGrroupEmpty(group, 'pull')"
                        @click="confirmAndRunGroupSequence(group, 'pull')"
                        class="mb-1 rounded-lg custom-menu-item"
                        color="primary"
                      ></v-list-item>
                      <v-divider class="my-1 mx-2"></v-divider>
                      <v-list-item
                        prepend-icon="mdi-pencil-outline"
                        :title="$t('edit_group')"
                        class="mb-1 rounded-lg custom-menu-item text-success"
                        base-color="success"
                        @click="openEditGroupDialog(group)"
                      ></v-list-item>
                      <v-list-item
                        prepend-icon="mdi-trash-can-outline"
                        :title="$t('deletePipeline')"
                        class="rounded-lg custom-menu-item text-error"
                        base-color="error"
                        @click="confirmDeleteGroup(group)"
                      ></v-list-item>
                    </v-list>
                  </v-menu>
                </div>
              </div>

              <!-- Pipeline Body -->
              <div
                class="px-2 py-2 flex-grow-1 custom-scrollbar"
                :class="{ 'is-scrollable': group?.screens?.length > 6 }"
              >
                <!-- Skeleton Loading -->
                <div
                  v-if="loading[`screens_${group?.id}`]"
                  class="d-flex flex-column"
                  style="gap: 8px"
                >
                  <div
                    v-for="n in 3"
                    :key="'skel-' + n"
                    class="skeleton-bone"
                    style="width: 100%; height: 44px; border-radius: 10px"
                  ></div>
                </div>

                <!-- Draggable Screen Items -->
                <draggable
                  v-else-if="!isGrroupEmpty(group)"
                  :list="group?.screens"
                  :group="'group-' + group?.id"
                  item-key="screen_id"
                  handle=".node-drag-handle"
                  class="pipeline-nodes-track"
                  @change="onDragChange($event, group)"
                >
                  <template #item="{ element, index }">
                    <div
                      v-show="
                        !appliedSearch ||
                        element?.screen
                          ?.toLowerCase()
                          ?.includes(appliedSearch.toLowerCase())
                      "
                      class="logic-node-card d-flex flex-wrap flex-sm-nowrap align-center"
                      :class="{
                        'is-active':
                          element?.push?.loading || element?.pull?.loading,
                        'is-success':
                          element.status === 2 || element.status === 'success',
                        'is-new-updates': element.status === 3,
                        'is-failed': element.status === 4,
                        'is-compact': isCompact(group?.id),
                      }"
                    >
                      <!-- Drag Handle (hidden on mobile) -->
                      <div class="node-drag-handle d-none d-sm-flex align-self-center">
                        <v-icon size="18" class="opacity-30" icon="mdi-drag-vertical"></v-icon>
                      </div>

                      <!-- Index (hidden on mobile) -->
                      <div class="node-id-tag d-none d-sm-flex align-self-center">{{ index + 1 }}</div>

                      <!-- Screen Title (Start side) -->
                      <div class="node-main flex-grow-1 mx-1 mx-sm-2 overflow-hidden d-flex align-center align-sm-start pt-1 pt-sm-0 mb-1 mb-sm-0" style="min-width: 100px;">
                        <div class="d-flex flex-column overflow-hidden flex-grow-1" style="min-width: 0;">
                          <span class="text-body-2 font-weight-bold node-screen-name text-truncate" style="line-height: 1.4; max-width: 100%;">
                            {{ element?.screen }}
                          </span>
                        </div>
                      </div>

                      <!-- End Side: Status + Actions -->
                      <div class="d-flex flex-wrap flex-sm-nowrap w-100 w-sm-auto align-center justify-space-between justify-sm-end flex-shrink-0 ms-0 ms-sm-auto ga-2 ga-sm-1 mt-1 mt-sm-0">
                        
                          <!-- Status & Alert Group -->
                          <div class="d-flex align-center ga-1">
                            <!-- Status Icon -->
                            <v-avatar
                              class="rounded node-status-avatar"
                              :color="element?.sync_error ? 'error' : statusScreen[element.status]?.color"
                              variant="tonal"
                            >
                              <v-tooltip v-if="element?.sync_error" activator="parent" location="top">{{ element?.sync_error }}</v-tooltip>
                              <v-icon
                                :icon="element?.sync_error ? 'mdi-alert-circle' : getStatusIcon(element.status)"
                                size="14"
                              ></v-icon>
                            </v-avatar>

                            <!-- Status Chip -->
                            <v-chip
                              class="type-chip-enhanced rounded font-weight-bold"
                              :color="statusScreen[element.status]?.color"
                              variant="tonal"
                            >
                              {{ element?.status_name }}
                            </v-chip>
                          </div>

                          <!-- Vertical Divider -->
                          <v-divider
                            v-if="element?.settings?.can_pull || element?.status != 2"
                            vertical
                            class="mx-1 opacity-20 d-none d-sm-block"
                            style="height: 16px; align-self: center;"
                          ></v-divider>

                          <!-- Actions -->
                          <div class="d-flex align-center ga-1">
                          <v-btn
                            v-if="element?.settings?.can_pull"
                            variant="text"
                            color="secondary"
                            class="node-action-btn rounded pa-0"
                            @click="syncScreen(element, 'pull')"
                            :loading="element?.pull?.loading"
                          >
                            <v-icon icon="mdi-cloud-download-outline" size="15"></v-icon>
                            <v-tooltip activator="parent" location="top" open-delay="300">{{ $t("download") }}</v-tooltip>
                          </v-btn>
                          <v-btn
                            variant="text"
                            color="secondary"
                            class="node-action-btn rounded pa-0"
                            @click="
                              OpenDialogSettingEdit(element.group_id, element, 'setting_edit')
                            "
                            :loading="element?.setting_edit?.loading"
                          >
                            <v-icon icon="mdi-cog-outline" size="15"></v-icon>
                            <v-tooltip activator="parent" location="top" open-delay="300">{{ $t("setting_edit") }}</v-tooltip>
                          </v-btn>
                          <v-btn
                            v-if="element?.status != 2"
                            variant="text"
                            color="primary"
                            class="node-action-btn rounded pa-0"
                            @click="syncScreen(element, 'push')"
                            :loading="element?.push?.loading"
                          >
                            <v-icon icon="mdi-cloud-upload-outline" size="15"></v-icon>
                            <v-tooltip activator="parent" location="top" open-delay="300">{{ $t("upload") }}</v-tooltip>
                          </v-btn>
                          <v-btn
                            variant="text"
                            color="error"
                            class="node-action-btn rounded pa-0"
                            @click="openScreenDialog(element, group)"
                          >
                            <v-icon icon="mdi-close" size="13"></v-icon>
                            <v-tooltip activator="parent" location="top" open-delay="300">{{ $t("remove_screen") }}</v-tooltip>
                          </v-btn>
                          </div>
                        </div>
                    </div>
                  </template>
                </draggable>

                <!-- Empty Pipeline State -->
                <div
                  v-else-if="isGrroupEmpty(group)"
                  class="empty-pipeline-state"
                >
                  <div class="empty-icon-container mb-3">
                    <v-icon
                      size="32"
                      color="primary"
                      class="opacity-30"
                      icon="mdi-connection"
                    ></v-icon>
                  </div>
                  <div
                    class="text-body-2 text-medium-emphasis font-weight-bold mb-1"
                  >
                    {{ $t("noScreensAttached") }}
                  </div>
                  <div class="text-caption text-medium-emphasis mb-4">
                    {{ $t("addScreensToSync") }}
                  </div>
                  <v-btn
                    variant="tonal"
                    size="small"
                    color="primary"
                    class="text-none rounded-lg font-weight-bold"
                    @click="showBulkScreenDialog(group)"
                    prepend-icon="mdi-plus"
                  >
                    {{ $t("attachScreens") }}
                  </v-btn>
                </div>
              </div>

              <!-- Pipeline Footer -->
              <div class="px-3 py-2 border-t d-flex justify-end align-center">
                <div class="d-flex ga-2 flex-grow-1 justify-end flex-wrap">
                  <template
                    v-if="
                      !(
                        loading[`pull_${group?.id}`] ||
                        loading[`push_${group?.id}`]
                      ) || stop_group_sequence
                    "
                  >
                    <custom-btn
                      v-if="!appliedSearch"
                      variant="tonal"
                      color="secondary"
                      icon="cloud-download-outline"
                      :label="$t('downloadAll')"
                      :loading="loading[`pull_${group?.id}`]"
                      :disabled="isGrroupEmpty(group, 'pull')"
                      :click="() => confirmAndRunGroupSequence(group, 'pull')"
                    />
                    <custom-btn
                      v-if="!appliedSearch"
                      variant="tonal"
                      color="primary"
                      icon="cloud-upload-outline"
                      :label="$t('uploadAll')"
                      :loading="loading[`push_${group?.id}`]"
                      :disabled="isGrroupEmpty(group, 'push')"
                      :click="() => confirmAndRunGroupSequence(group, 'push')"
                    />
                  </template>
                  <template v-else>
                    <div class="d-flex w-100 justify-space-between align-center">
                      <div class="d-flex align-center ga-2">
                        <span
                          class="text-caption font-weight-bold text-medium-emphasis"
                          >{{ $t("syncing") }}</span
                        >
                        <v-progress-circular
                          indeterminate
                          size="16"
                          width="2"
                          color="primary"
                        ></v-progress-circular>
                      </div>
                      <custom-btn
                        color="error"
                        icon="stop"
                        :label="$t('stop')"
                        :click="() => stop_group_sequence = true"
                      />
                    </div>
                  </template>
                </div>
              </div>
            </v-card>
          </v-col>

          <!-- No Pipelines Empty State -->
          <v-col
            cols="12"
            v-if="!loading?.groups && filteredGroups.length === 0"
          >
            <div class="empty-main-state pa-12 text-center">
              <div class="d-inline-flex pa-4 rounded-circle mb-4" style="background-color: rgba(var(--v-theme-primary), 0.08)">
                <v-icon
                  size="48"
                  color="primary"
                  class="opacity-40"
                  icon="mdi-pipe-disconnected"
                ></v-icon>
              </div>
              <h3 class="text-h6 font-weight-bold text-primary mb-2">
                {{
                  appliedSearch
                    ? $t("noMatchingPipelines")
                    : $t("noActivePipelines")
                }}
              </h3>
              <p
                class="text-body-2 text-medium-emphasis mb-6 mx-auto"
                style="max-width: 360px"
              >
                {{
                  appliedSearch
                    ? $t("adjustSearch")
                    : $t("buildFirstWorkflow")
                }}
              </p>
              <custom-btn
                v-if="!appliedSearch"
                type="create"
                :label="$t('createFirstPipeline')"
                :click="() => showAddGroup = true"
              />
              <custom-btn
                v-else
                type="cancel"
                :label="$t('clearSearch')"
                :click="handleClearSearch"
              />
            </div>
          </v-col>
        </v-row>
      </div>
    </v-card>

    <!-- Bulk Screen Assignment Dialog -->
    <custom-dialog
      v-model="assignDialog.show"
      width="520"
      height="auto"
      :title="$t('attachScreens')"
    >
      <template v-slot>
        <v-container class="pa-8 py-5">
          <!-- Screen Selection (Multi-Add to Group) -->
          <div v-if="assignDialog.mode === 'group'" class="mb-3">
            <auto-list
              v-model="assignDialog.selectedScreens"
              name="parent_screen"
              :label="$t('screens')"
              hideDetails
              multiple
              :objects="screens_list"
            ></auto-list>
          </div>

          <div class="d-flex ga-3 mt-7">
            <custom-btn
              type="cancel"
              :label="$t('syncCancel')"
              :click="() => assignDialog.show = false"
              class="flex-grow-1"
            />
            <custom-btn
              type="ok"
              :label="$t('syncConfirm')"
              :loading="assignDialog?.loading"
              :click="confirmAssignment"
              class="flex-grow-1"
            />
          </div>
        </v-container>
      </template>
    </custom-dialog>

    <!-- Create / Edit Group Dialog -->
    <custom-dialog
      v-model="showAddGroup"
      width="450"
      height="auto"
      :title="$t('createPipeline')"
    >
      <template v-slot>
        <v-container class="pa-8 py-5">
          <v-form ref="group_form">
            <fields :data="group_data" url="screen-sync" :attr="{}"></fields>
          </v-form>

          <div class="d-flex ga-3 mt-7">
            <custom-btn
              type="cancel"
              :label="$t('syncCancel')"
              :click="() => showAddGroup = false"
              class="flex-grow-1"
            />
            <custom-btn
              v-if="!group_data?.id"
              type="save"
              :label="$t('createPipeline')"
              :loading="loading?.group_btn"
              :click="createGroup"
              class="flex-grow-1"
            />
            <custom-btn
              v-else
              type="update"
              :label="$t('edit_group')"
              :loading="loading?.group_btn"
              :click="editGroup"
              class="flex-grow-1"
            />
          </div>
        </v-container>
      </template>
    </custom-dialog>

    <!-- Confirmation Dialog -->
    <confirm-dialog
      v-model="confirmDialog.show"
      :title="confirmDialog.title"
      :message="confirmDialog.message"
      :type="confirmDialog.type || 'warning'"
      :confirmBtn="confirmDialog.onConfirm"
      :loading="confirmDialog?.loading"
      :text_right="$t('syncConfirm')"
      :text_left="$t('syncCancel')"
    />
  </div>

  <!-- Sequence Error Dialog -->
  <v-dialog v-model="errorDialog.show" max-width="480" persistent>
    <v-card class="rounded-xl pa-8 text-center" elevation="2">
      <div
        class="d-inline-flex pa-3 rounded-circle mb-4 mx-auto"
        style="background-color: rgba(var(--v-theme-error), 0.1)"
      >
        <v-icon
          color="error"
          size="28"
          icon="mdi-alert-circle-outline"
        ></v-icon>
      </div>
      <h2 class="text-h6 font-weight-bold mb-2">
        {{ $t("errorDialog.title") }}
      </h2>
      <p class="text-body-2 text-medium-emphasis mb-4">
        {{ $t("errorDialog.subtitle") }}
      </p>

      <div
        class="pa-4 mb-6 rounded-lg text-start"
        style="
          background-color: rgba(var(--v-theme-error), 0.04);
          border: 1px solid rgba(var(--v-theme-error), 0.12);
        "
      >
        <div class="d-flex align-center ga-2 mb-2">
          <v-icon icon="mdi-monitor" size="16" color="error"></v-icon>
          <span class="text-body-2 font-weight-bold">{{
            errorDialog.screenName
          }}</span>
        </div>
        <div class="text-body-2 text-medium-emphasis">
          {{ errorDialog.errorMessage }}
        </div>
        <div class="text-caption text-medium-emphasis mt-2">
          {{
            $t("errorDialog.progress", {
              current: errorDialog.currentIndex,
              total: errorDialog.totalCount,
            })
          }}
        </div>
      </div>

      <div class="d-flex ga-3">
        <custom-btn
          color="error"
          icon="stop-circle-outline"
          :label="$t('errorDialog.stop')"
          :click="() => resolveErrorDialog(false)"
          class="flex-grow-1"
        />
        <custom-btn
          color="primary"
          icon="play-circle-outline"
          :label="$t('errorDialog.continue')"
          :click="() => resolveErrorDialog(true)"
          class="flex-grow-1"
        />
      </div>
    </v-card>
  </v-dialog>

  <!-- Settings Edit Dialog -->
  <v-dialog v-model="dialog_setting_edit" max-width="900">
    <v-card>
      <v-card-title class="text-h5 bg-primary text-white pa-4">
        {{ $t("setting_edit") }}
      </v-card-title>

      <v-card-text class="pa-4">
        <json-field
          v-model="single_group.settings"
          :label="$t('setting_data')"
          :indentation="3"
          auto-grow
          variant="outlined"
          rows="10"
          :rules="[jsonRule]"
          hide-details="auto"
          class="font-monospace"
        >
        </json-field>
      </v-card-text>
      <v-card-actions class="pa-4">
        <v-spacer></v-spacer>
        <v-btn
          color="grey-darken-1"
          variant="text"
          @click="dialog_setting_edit = false"
          >{{ $t("cancel") }}</v-btn
        >
        <v-btn
          color="success"
          variant="text"
          :disabled="!isValidJson"
          @click="saveSettingEdit"
          :loading="loading_save"
          >{{ $t("save") }}</v-btn
        >
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script>
import draggable from "vuedraggable";

export default {
  components: {
    draggable,
  },
  data() {
    return {
      loading: {},
      loading_save: false,
      group_data: {},
      errorDialog: {},
      single_group: {},
      dialog_setting_edit: false,

      items: [],
      screens_list: [],
      sync_groups: [],

      url: "sync/screens/",
      url_groups: "sync/groups/",
      searchInput: "",
      appliedSearch: "",

      dialog_delete_group: false,
      stop_group_sequence: false,

      activityDrawer: false,
      globalSearch: "",
      isSyncingNew: false,
      assignDialog: {
        show: false,
        mode: "screen",
        screen: null,
        group: null,
        selectedGroups: [],
        selectedScreens: [],
      },
      showAddGroup: false,
      openPanels: [],
      compactGroups: new Set(),
      confirmDialog: {
        show: false,
        title: "",
        message: "",
        onConfirm: () => {},
      },
      statusScreen: {
        1: { color: "", icon: "mdi-sync-off" },
        2: { color: "teal", icon: "mdi-sync" },
        3: { color: "secondary", icon: "mdi-sync-alert" },
        4: { color: "error", icon: "mdi-alert-circle-outline" },
      },
      newGroupName: "",
    };
  },
  created() {
    this.getGroup();
  },
  computed: {
    isValidJson() {
      try {
        JSON.parse(this.single_group?.settings);
        return true;
      } catch (e) {
        return false;
      }
    },
    filteredGroups() {
      let groups = this.sync_groups;
      const q = (this.appliedSearch || "")?.toLowerCase();

      if (q) {
        groups = groups.filter(
          (g) =>
            g.name_ar?.toLowerCase()?.includes(q) ||
            g.screens.some((s) => s?.screen?.toLowerCase()?.includes(q))
        );
      }
      return groups;
    },
    metricCards() {
      return [
        {
          key: "syncedScreens",
          label: this.$t("syncedScreens"),
          value: this.getMaterixData()?.synced,
          icon: "mdi-check-circle-outline",
          color: "teal",
          colorClass: "teal",
          themeColor: "success",
        },
        {
          key: "needUpdateScreens",
          label: this.$t("needUpdateScreens"),
          value: this.getMaterixData()?.update,
          icon: "mdi-sync-alert",
          color: "amber",
          colorClass: "amber",
          themeColor: "warning",
        },

        {
          key: "notSyncedScreens",
          label: this.$t("notSyncedScreens"),
          value: this.getMaterixData()?.unsynced,
          icon: "mdi-sync-off",
          color: "slate",
          colorClass: "slate",
          themeColor: "secondary",
        },
        {
          key: "totalScreens",
          label: this.$t("totalScreens"),
          value: this.screens_list?.length,
          icon: "mdi-monitor-dashboard",
          color: "indigo",
          colorClass: "indigo",
          themeColor: "primary",
        },
      ];
    },
  },
  watch: {
    searchInput(newVal) {
      if (!newVal) {
        this.appliedSearch = "";
      }
    },
  },
  methods: {
    jsonRule(value) {
      if (!value) return this.$t("input_required");
      try {
        JSON.parse(value);
        return true;
      } catch (e) {
        return this.$t("this_json_is_not_true");
      }
    },
    async getGroup() {
      try {
        this.loading.groups = true;
        const response = await this.$axios("sync/groups/all/");
        this.sync_groups = response.data?.data?.sort((a, b) => a.id - b.id);
        await this.getData();
      } catch (error) {
        console.log(error);
      } finally {
        this.loading.groups = false;
      }
    },

    async getData(fk_group) {
      try {
        if (!this.loading?.groups) {
          this.loading[`screens_${fk_group}`] = true;
        }
        const response = await this.$axios(this.url + "all/");
        this.items = response.data?.data;
        await this.filter_items(this.items);

        this.screens_list = response.data?.data
          ?.filter((sc) => sc?.screen)
          ?.map((s) => ({ ...s, name: s?.screen }));
      } catch (error) {
        console.log(error);
      } finally {
        this.loading[`screens_${fk_group}`] = false;
      }
    },
    // formate and joins the screens to its own group
    async filter_items(items) {
      let result = this.sync_groups?.reduce((acc, obj) => {
        acc[obj?.name_ar] = [];
        return acc;
      }, {});

      items.forEach((screen) => {
        screen.current_groups.forEach((group) => {
          const data = {
            id: screen.id,
            fk_screen: screen.fk_screen,
            status: screen.status,
            last_synced_at: screen.last_synced_at,

            main_model: screen.main_model,
            remote_prefix_url: screen.remote_prefix_url,
            screen: screen.screen,
            status_name: screen.status_name,
            screen_icon: screen.screen_icon,

            group_id: group.id,
            groups: [group.fk_sync_group],
            fk_sync_group: group.fk_sync_group,
            group_name: group.group_name,
            order: group.order,
            settings: group.settings,
            screens: [],

            settings_edit_loading: false,
          };

          if (!Array?.isArray(result[group.group_name])) {
            result[group.group_name] = [];
          }

          result[group.group_name].push(data);
        });
      });
      for (const key in result) {
        if (
          Object.prototype.hasOwnProperty.call(result, key) &&
          Array.isArray(result[key])
        ) {
          if (this.sync_groups.find((g) => g?.name_ar == key)) {
            this.sync_groups.find((g) => g?.name_ar == key).screens = result[key].sort(
              (a, b) => a.order - b.order
            );
          }
        }
      }
    },

    async syncScreen(screen, method, group) {
      try {
        if (!screen[method]) {
          screen[method] = {};
        }
        screen[method].loading = true;
        const res = await this.$axios(`sync/screens/${screen.id}/${method}-by-id/`, {
          params: {
            group: screen.fk_sync_group,
          },
        });
        const res_data = res?.data?.data;
        if (method == "push") {
          this.updateScreensStatus(res_data?.screen_id, res_data);
        }
        this.$snack("success", {
          message: `${screen?.screen} ( ${res_data?.sync_status_display} )`,
        });
        // await this.getData();
      } catch (error) {
        const err = error?.response?.data;
        if (method == "push" && !err?.success && error?.response) {
          screen.status_name = "فشلت المزامنه";
          screen.status = 4;
          console.log(err);
          screen.sync_error = err?.message;
          return false;
        }
        console.log(error);
        return false;
      } finally {
        screen[method].loading = false;
      }
    },
    updateScreensStatus(fk_screen, new_data) {
      for (const group of this.sync_groups) {
        const screens = group?.screens;

        if (!screens) continue;
        let screen = screens?.find((s) => s?.id == fk_screen);
        if (screen) {
          screen.status = new_data?.sync_status;
          screen.status_name = new_data?.sync_status_display;
        }
      }
    },

    async runGroupSequence(group, method) {
      try {
        this.confirmDialog.show = false;
        this.loading[`${method}_${group?.id}`] = true;
        for (const screen of group.screens?.filter((s) =>
          method == "pull" ? s?.settings?.can_pull : s?.status != 2
        )) {
          const res = await this.syncScreen(screen, method);
          if (res == false || this.stop_group_sequence) {
            this.stop_group_sequence = false;
            break;
          }
        }
      } catch (error) {
        console.log(error);
      } finally {
        this.loading[`${method}_${group?.id}`] = false;
      }
    },

    confirmAndRunGroupSequence(group, type = "push") {
      console.log(group.screens?.filter((s) => s?.settings?.can_pull)?.length);
      const title =
        type === "push"
          ? this.$t("uploadAllConfirmTitle")
          : this.$t("downloadAllConfirmTitle");
      const message =
        type === "push"
          ? this.$t("uploadAllConfirmMsg", {
              count: group.screens?.filter((s) => s?.status != 2)?.length,
            })
          : this.$t("downloadAllConfirmMsg", {
              count: group.screens?.filter((s) => s?.settings?.can_pull)?.length,
            });

      this.openConfirm(
        title,
        message,
        () => {
          this.runGroupSequence(group, type);
        },
        "primary"
      );
    },

    async syncAllNewScreens() {
      try {
        this.loading.sync_screen = true;
        await this.$axios(this.url + "regester-screen/");
        await this.getGroup();
      } catch (error) {
        console.log(error);
      } finally {
        this.loading.sync_screen = false;
        this.loading.groups = false;
      }
    },

    async onDragChange(evt, group) {
      try {
        const elm = evt?.moved;
        const res = await this.$axios.put(
          `sync/screens/${elm?.element?.id}/assign-order/`,
          {
            order: elm?.newIndex + 1,
            group: group?.id,
          }
        );
      } catch (error) {
        // await this.getData();
        console.log(error);
      }
    },
    async OpenDialogSettingEdit(id, screen, method) {
      if (!screen[method]) {
        screen[method] = {};
      }
      screen[method].loading = true;
      if (id) {
        const res = await this.$axios(`sync/screen-group/${id}`);
        if (res) {
          this.single_group = {
            ...res.data.data,
            settings: JSON.stringify(res.data.data.settings, null, 2),
          };

          this.dialog_setting_edit = true;
        }
      } else {
        this.$alert("errorData", { message: "error in response" + res });
      }
      screen[method].loading = false;
    },

    async saveSettingEdit() {
      if (!this.single_group?.id) return;
      try {
        this.loading_save = true;
        const res = await this.$axios.put(`sync/screen-group/${this.single_group.id}/`, {
          ...this.single_group,
          settings: JSON.parse(this.single_group?.settings),
        });
        if (
          res.success === true ||
          res?.data?.success == true ||
          res?.data?.data?.success == true
        ) {
          this.$snack("success", { message: this.$t("saved_successfully") });
          this.dialog_setting_edit = false;
        } else {
          this.$alert("errorData", { message: "error in response" + res });
        }
      } catch (e) {
        this.$alert("errorData", { message: e });
      } finally {
        this.loading_save = false;
      }
    },

    getStatusColor(status) {
      if (status == 3) return "warning";
      if (status == 2) return "success";
      if (status == 4) return "error";
      return "grey";
    },
    getStatusIcon(status) {
      if (status == 3) return "mdi-timer-sand";
      if (status == 2) return "mdi-check-circle";
      if (status == 4) return "mdi-alert-circle";
      return "mdi-clock-outline";
    },

    openConfirm(title, message, onConfirm, type = "error") {
      this.confirmDialog = {
        show: true,
        title,
        message,
        onConfirm,
        type,
      };
    },
    isCompact(groupId) {
      return this.compactGroups.has(groupId);
    },
    toggleCompact(groupId) {
      if (this.compactGroups.has(groupId)) this.compactGroups.delete(groupId);
      else this.compactGroups.add(groupId);
    },

    getHealthColor(rate) {
      if (rate > 90) return "#10b981";
      if (rate > 70) return "#f59e0b";
      return "#ef4444";
    },

    // getGroupFailedCount(group) {
    //   return group?.screens?.filter((s) => s.status === "failed").length;
    // },

    showBulkScreenDialog(group) {
      this.assignDialog = {
        show: true,
        mode: "group",
        group,
        selectedScreens: [],
        selectedGroups: [group.id],
      };
    },
    async confirmAssignment() {
      try {
        this.assignDialog.loading = true;
        await this.$axios.post("sync/screens/assign-screens-to-group/", {
          screens: this.assignDialog?.selectedScreens,
          group: this.assignDialog?.group?.id,
        });
        this.getData(this.assignDialog?.group?.id);
        this.assignDialog.show = false;
      } catch (error) {
        console.log(error);
        this.assignDialog.loading = false;
      }
    },
    async createGroup() {
      try {
        if (await this.$validate(this.$refs["group_form"])) {
          this.loading.group_btn = true;
          await this.$axios?.post(this.url_groups, this.group_data);
          this.$snack("added");
          this.getGroup();
          this.showAddGroup = false;
        }
      } catch (error) {
        console.log(error);
      } finally {
        this.loading.group_btn = false;
      }
    },
    async editGroup() {
      try {
        if (await this.$validate(this.$refs["group_form"])) {
          this.loading.group_btn = true;
          await this.$axios?.put(
            this.url_groups + this.group_data?.id + "/",
            this.group_data
          );
          this.$snack("update");
          this.getGroup();
          this.showAddGroup = false;
        }
      } catch (error) {
        console.log(error);
      } finally {
        this.loading.group_btn = false;
      }
    },

    // openGroupDialog() {
    //   this.openConfirm(
    //     this.$t("deletePipelineConfirm"),
    //     this.$t("deletePipelineMsg", { name: group?.name || "" }),
    //     () => this.confirmDeleteGroup(groupId)
    //   );
    // },
    openEditGroupDialog(group) {
      this.group_data = group;
      this.showAddGroup = true;
    },
    confirmDeleteGroup(group) {
      this.openConfirm(
        this.$t("removeGroupConfirm"),
        this.$t("removeGroupMsg", {
          pipeline: group?.name_ar,
        }),
        () => this.removeGroup(group?.id)
      );
    },
    async removeGroup(groupId) {
      try {
        this.confirmDialog.loading = true;
        await this.$axios.delete(`sync/screens/${groupId}/delete-group/`);
        this.$snack("success");
        await this.getGroup();
        this.confirmDialog.show = false;
      } catch (error) {
        console.log(error);
      } finally {
        this.confirmDialog.loading = false;
      }
    },

    openScreenDialog(screen, group) {
      this.openConfirm(
        this.$t("removeScreenConfirm"),
        this.$t("removeScreenMsg", {
          screen: screen?.screen,
          pipeline: group?.name_ar,
        }),
        () => this.removeScreenFromGroup(screen?.group_id)
      );
    },
    async removeScreenFromGroup(groupId) {
      try {
        this.confirmDialog.loading = true;
        const res = await this.$axios.delete(
          `sync/screens/${groupId}/disengagement-from-group/`
        );
        this.$snack("success", { message: res?.data?.message });
        await this.getData();
        this.confirmDialog.show = false;
      } catch (error) {
        console.log(error);
      } finally {
        this.confirmDialog.loading = false;
      }
    },

    getMaterixData() {
      if (this.sync_groups?.length) {
        const status_labels = {
          1: "unsynced",
          2: "synced",
          3: "update",
        };

        const seen = new Set();
        const counts = {
          unsynced: 0,
          synced: 0,
          update: 0,
        };

        for (const group of this.sync_groups) {
          const screens = group?.screens || [];

          for (const s of screens) {
            if (!s || s?.id == null || seen?.has(s?.id)) continue;

            seen?.add(s?.id);

            const status = s?.status;
            if (status == null) continue;
            counts[status_labels[status]] = (counts[status_labels[status]] || 0) + 1;
          }
        }

        return counts;
      }
    },

    async handleSearch() {
      this.loading.groups = true;
      this.appliedSearch = this.searchInput;

      this.loading.groups = false;
    },
    handleClearSearch() {
      this.searchInput = "";
      this.appliedSearch = "";
      this.loading.groups = false;
    },
    getLogIcon(type) {
      const icons = {
        success: "mdi-check-circle",
        error: "mdi-alert-circle",
        upload: "mdi-cloud-upload",
        download: "mdi-cloud-download",
        info: "mdi-information",
      };
      return icons[type] || "mdi-text-box-outline";
    },
    formatTime(ts) {
      if (!ts) return "";
      return new Date(ts).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
    },

    resolveErrorDialog(continueSeq) {
      if (this.errorDialog.resolve) {
        this.errorDialog.resolve(continueSeq);
      }
      this.errorDialog.show = false;
    },

    isGrroupEmpty(group, method = false) {
      if (method) {
        return (
          group?.screens?.length === 0 ||
          !group?.screens?.find((s) =>
            method == "pull" ? s?.settings?.can_pull : [1, 3, 4]?.includes(s?.status)
          )
        );
      }
      return group?.screens?.length === 0;
    },
  },
};
</script>

<style scoped>
/* ═══════════════════════════════════════
   STAT CARDS (ServicesLogView Pattern)
   ═══════════════════════════════════════ */

.relative-z {
  position: relative;
  z-index: 2;
}

.premium-stat-card {
  background: linear-gradient(
    145deg,
    rgb(var(--v-theme-surface)) 0%,
    rgba(var(--v-theme-surface), 0.95) 100%
  ) !important;
  border-radius: 12px !important;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.06) !important;
  transition: all 0.4s cubic-bezier(0.4, 0, 0.2, 1);
  overflow: hidden;
  position: relative;
  box-shadow: 0 2px 8px rgba(var(--v-theme-on-surface), 0.04) !important;
}

.premium-stat-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 28px rgba(var(--v-theme-on-surface), 0.08) !important;
  border-color: rgba(var(--v-theme-on-surface), 0.12) !important;
}

.card-glass-shine {
  position: absolute;
  top: -50%;
  left: -50%;
  width: 200%;
  height: 200%;
  background: radial-gradient(
    circle,
    rgba(var(--v-theme-on-surface), 0.1) 0%,
    transparent 60%
  );
  opacity: 0;
  transition: opacity 0.4s ease;
  pointer-events: none;
}

.premium-stat-card:hover .card-glass-shine {
  opacity: 1;
}

.stat-icon-wrapper {
  width: 54px;
  height: 54px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
  border: 1px solid transparent;
  flex-shrink: 0;
}

.icon-inner-bg {
  position: absolute;
  inset: 0;
  opacity: 0.1;
  z-index: 1;
}

.border-primary {
  border-color: rgba(var(--v-theme-primary), 0.2) !important;
}
.border-success {
  border-color: rgba(var(--v-theme-success), 0.2) !important;
}
.border-warning {
  border-color: rgba(var(--v-theme-warning), 0.2) !important;
}
.border-error {
  border-color: rgba(var(--v-theme-error), 0.2) !important;
}
.border-secondary {
  border-color: rgba(var(--v-theme-secondary), 0.2) !important;
}

.bg-primary-faint {
  background-color: rgb(var(--v-theme-primary));
}
.bg-success-faint {
  background-color: rgb(var(--v-theme-success));
}
.bg-warning-faint {
  background-color: rgb(var(--v-theme-warning));
}
.bg-error-faint {
  background-color: rgb(var(--v-theme-error));
}
.bg-secondary-faint {
  background-color: rgb(var(--v-theme-secondary));
}

.label-stat-pro {
  color: rgba(var(--v-theme-on-surface), 0.7);
  font-size: 0.95rem !important;
  line-height: 1.4;
}

.value-stat-pro {
  font-size: 1.8rem !important;
  line-height: 1.1;
  letter-spacing: 0px;
}

@media (max-width: 599px) {
  .label-stat-pro {
    font-size: 0.85rem !important;
  }
  .value-stat-pro {
    font-size: 1.4rem !important;
  }
  .stat-icon-wrapper {
    width: 44px !important;
    height: 44px !important;
  }
}

.side-accent {
  position: absolute;
  top: 25%;
  bottom: 25%;
  right: 0;
  width: 3px;
  border-radius: 4px 0 0 4px;
  opacity: 0.6;
}

html[dir="rtl"] .side-accent {
  right: auto;
  left: 0;
  border-radius: 0 4px 4px 0;
}

.bg-primary {
  background-color: rgb(var(--v-theme-primary));
}
.bg-success {
  background-color: rgb(var(--v-theme-success));
}
.bg-warning {
  background-color: rgb(var(--v-theme-warning));
}
.bg-error {
  background-color: rgb(var(--v-theme-error));
}
.bg-secondary {
  background-color: rgb(var(--v-theme-secondary));
}

.sync-pulse-btn {
  animation: gentle-pulse 2s infinite;
}

@keyframes gentle-pulse {
  0%,
  100% {
    box-shadow: 0 0 0 0 rgba(var(--v-theme-primary), 0.3);
  }
  50% {
    box-shadow: 0 0 0 6px rgba(var(--v-theme-primary), 0);
  }
}

/* ═══════════════════════════════════════
   SEARCH FIELD (Uses sidebar.css globals)
   ═══════════════════════════════════════ */

.sync-search-responsive {
  max-width: 300px;
  min-width: 200px;
}

@media (max-width: 599px) {
  .sync-search-responsive {
    min-width: 100%;
    max-width: 100%;
    order: 10;
  }
}

/* ═══════════════════════════════════════
   PIPELINE CARDS
   ═══════════════════════════════════════ */

.pipeline-card {
  transition: border-color 0.2s ease;
  background: rgba(var(--v-theme-surface), 1);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08) !important;
  border-radius: 12px !important;
}

.pipeline-card:hover {
  border-color: rgba(var(--v-theme-primary), 0.2) !important;
}

.pipeline-card-header {
  background: rgba(var(--v-theme-primary), 0.02);
}

/* ═══════════════════════════════════════
   LOGIC NODE CARDS (Screen Items)
   ═══════════════════════════════════════ */

.logic-node-card {
  background: rgba(var(--v-theme-surface), 1);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.07);
  border-radius: 8px;
  padding: 7px 10px;
  margin-bottom: 5px;
  display: flex;
  align-items: center;
  transition: border-color 0.15s ease, background 0.15s ease;
  gap: 6px;
}

@media (max-width: 599px) {
  .logic-node-card {
    padding: 7px 8px;
    margin-bottom: 4px;
    border-radius: 6px;
  }
}

.logic-node-card:hover {
  border-color: rgba(var(--v-theme-primary), 0.15);
}

.logic-node-card.is-compact {
  padding: 5px 8px;
  margin-bottom: 3px;
  border-radius: 6px;
}

.logic-node-card.is-compact .type-chip-enhanced {
  display: none;
}

.logic-node-card.is-active {
  border-color: rgba(var(--v-theme-primary), 0.4);
  background: rgba(var(--v-theme-primary), 0.02);
}

.logic-node-card.is-success {
  border-inline-end: 4px solid rgb(var(--v-theme-success));
}

.logic-node-card.is-failed {
  border-inline-end: 4px solid rgb(var(--v-theme-error));
  background: rgba(var(--v-theme-error), 0.02);
}

.logic-node-card.is-new-updates {
  border-inline-end: 4px solid rgb(var(--v-theme-warning));
  background: rgba(var(--v-theme-warning), 0.02);
}

/* Screen Name */
.node-screen-name {
  font-size: 0.9rem !important;
  color: rgb(var(--v-theme-on-surface));
}

@media (max-width: 599px) {
  .node-screen-name {
    font-size: 0.8rem !important;
  }
}

/* Drag Handle */
.node-drag-handle {
  cursor: grab;
  padding: 4px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  transition: background 0.15s ease, color 0.15s ease;
  flex-shrink: 0;
}

.node-drag-handle:hover {
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: rgb(var(--v-theme-primary));
}

.node-drag-handle:active {
  cursor: grabbing;
}

/* Index Tag */
.node-id-tag {
  font-size: 10px;
  font-weight: 800;
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
  width: 22px;
  height: 22px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-inline-start: 4px;
}

/* Type Chips */
.type-chip-enhanced {
  font-size: 10px !important;
  text-transform: uppercase;
  font-weight: 700;
  letter-spacing: 0.5px;
  flex-shrink: 0;
  height: 26px !important;
  padding: 0 8px !important;
}

@media (max-width: 599px) {
  .type-chip-enhanced {
    font-size: 9px !important;
    height: 22px !important;
    padding: 0 6px !important;
  }
}

/* Avatar Status */
.node-status-avatar {
  width: 26px !important;
  height: 26px !important;
}
@media (max-width: 599px) {
  .node-status-avatar {
    width: 22px !important;
    height: 22px !important;
  }
}

/* Pipeline Add Btn */
.pipeline-add-btn {
  font-size: 11px !important;
  letter-spacing: 0px !important;
  text-transform: none !important;
  height: 26px !important;
}
@media (max-width: 599px) {
  .pipeline-add-btn {
    font-size: 10px !important;
    height: 24px !important;
    padding: 0 6px !important;
  }
}

/* Custom Dropdown Menu */
.custom-dropdown-menu {
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}

.custom-menu-item {
  transition: all 0.2s ease;
}

.custom-menu-item:hover {
  background-color: rgba(var(--v-theme-on-surface), 0.04);
}

/* Node Actions */
.node-actions-wrapper {
  background: rgba(var(--v-theme-on-surface), 0.02);
  border-radius: 8px;
  padding: 2px;
  display: flex;
  align-items: center;
  gap: 2px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.04);
}

.node-action-btn {
  opacity: 0.65;
  transition: opacity 0.15s ease, background 0.15s ease !important;
  width: 26px !important;
  height: 26px !important;
  min-width: 26px !important;
}

@media (max-width: 599px) {
  .node-action-btn {
    width: 24px !important;
    height: 24px !important;
    min-width: 24px !important;
  }
}

.node-action-btn:hover {
  opacity: 1 !important;
  background: rgba(var(--v-theme-on-surface), 0.06) !important;
}

.node-status-indicator {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

/* ═══════════════════════════════════════
   SCROLLABLE AREA
   ═══════════════════════════════════════ */

.is-scrollable {
  max-height: 380px;
  overflow-y: auto;
}

/* ═══════════════════════════════════════
   EMPTY STATES
   ═══════════════════════════════════════ */

.empty-pipeline-state {
  padding: 32px 16px;
  text-align: center;
  border: 2px dashed rgba(var(--v-theme-primary), 0.12);
  border-radius: 12px;
  background: rgba(var(--v-theme-primary), 0.02);
}

@media (max-width: 599px) {
  .empty-pipeline-state {
    padding: 24px 12px;
  }
}

.empty-icon-container {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: rgba(var(--v-theme-primary), 0.06);
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto;
}

.empty-main-state {
  border: 2px dashed rgba(var(--v-theme-primary), 0.1);
  border-radius: 16px;
  background: rgba(var(--v-theme-primary), 0.02);
}

@media (max-width: 599px) {
  .empty-main-state {
    padding: 32px 16px !important;
  }
}

/* ═══════════════════════════════════════
   SKELETON LOADING
   ═══════════════════════════════════════ */

.skeleton-bone {
  background: rgba(var(--v-theme-on-surface), 0.06);
  border-radius: 8px;
  position: relative;
  overflow: hidden;
}

.skeleton-bone::after {
  content: "";
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(var(--v-theme-on-surface), 0.06) 50%,
    transparent 100%
  );
  animation: skeleton-shimmer 1.6s ease-in-out infinite;
}

@keyframes skeleton-shimmer {
  0% {
    left: -100%;
  }
  100% {
    left: 100%;
  }
}

/* ═══════════════════════════════════════
   SCROLLBAR
   ═══════════════════════════════════════ */

.custom-scrollbar::-webkit-scrollbar {
  width: 4px;
}

.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}

.custom-scrollbar::-webkit-scrollbar-thumb {
  background: rgba(var(--v-theme-on-surface), 0.12);
  border-radius: 10px;
}

.custom-scrollbar::-webkit-scrollbar-thumb:hover {
  background: rgba(var(--v-theme-on-surface), 0.2);
}
</style>
