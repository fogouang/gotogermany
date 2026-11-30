<template>
  <div class="space-y-8 pb-10 text-td-text">
    <header>
      <p class="text-sm text-gray-600">
        {{ result.exam_name }} · {{ t("testdaf.result.subject", { n: result.subject_number }) }}
        <template v-if="submittedAt"> · {{ t("testdaf.result.submitted_at", { date: submittedAt }) }}</template>
      </p>
      <h1 class="mt-1 text-3xl font-bold">{{ t("testdaf.result.title") }}</h1>
    </header>

    <TdResultCards :modules="modules" :correction="correction" :subject-id="result.subject_id" />
    <p class="text-xs leading-relaxed text-gray-600">{{ t("testdaf.result.disclaimer") }}</p>

    <template v-for="m in modules" :key="m.slug">
      <TdResultSchreiben v-if="isSchreiben(m)" :module="m" :correction="correction" @open="goToCorrection" />
      <TdResultModule v-else :module="m" />
    </template>

    <div class="flex flex-wrap gap-3">
      <AppButton :label="t('result.my_results')" icon="pi pi-trophy" @click="navigateTo(localePath('/dashboard/resultats'))" />
      <AppButton
        variant="secondary"
        :label="t('result.another_module')"
        icon="pi pi-list"
        @click="navigateTo(localePath(`/dashboard/examens/${slug}/${result.subject_id}`))"
      />
      <AppButton
        variant="ghost"
        :label="t('result.back_to_exams')"
        icon="pi pi-arrow-left"
        @click="navigateTo(localePath('/dashboard/examens'))"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import type { SessionResultResponse } from "#shared/api";
import AppButton from "~/components/ui/AppButton.vue";
import TdResultCards from "~/components/testdaf/TdResultCards.vue";
import TdResultModule from "~/components/testdaf/TdResultModule.vue";
import TdResultSchreiben from "~/components/testdaf/TdResultSchreiben.vue";

const props = defineProps<{ result: SessionResultResponse; correction: any; slug: string }>();

const { t, locale } = useI18n();
const localePath = useLocalePath();

const isSchreiben = (m: any) => String(m.slug || "").toLowerCase().includes("schreib");

const modules = computed(() => props.result.modules ?? []);

const submittedAt = computed(() =>
  props.result.submitted_at
    ? new Date(props.result.submitted_at).toLocaleString(locale.value, { dateStyle: "short", timeStyle: "short" })
    : "",
);

const goToCorrection = () =>
  navigateTo(localePath(`/dashboard/examens/${props.slug}/correction/${props.result.session_id}`));
</script>