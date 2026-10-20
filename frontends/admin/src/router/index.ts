import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: () => import('../views/DashboardView.vue'),
    },
    {
      path: '/devices',
      name: 'devices',
      component: () => import('../views/DevicesView.vue'),
    },
    {
      path: '/manualadopt',
      name: 'manualadopt',
      component: () => import('../views/ManualAdoptView.vue'),
    },
    {
      path: '/content',
      name: 'content',
      component: () => import('../views/ContentView.vue'),
    },
    {
      path: '/content/new',
      name: 'content-new',
      component: () => import('../views/ContentEditView.vue'),
    },
    {
      path: '/content/:id/edit',
      name: 'content-edit',
      component: () => import('../views/ContentEditView.vue'),
    },
    {
      path: '/content/:id/copy',
      name: 'content-copy',
      component: () => import('../views/ContentEditView.vue'),
    },
    {
      path: '/contenttypes',
      name: 'contenttypes',
      component: () => import('../views/ContentTypesView.vue'),
    },
    {
      path: '/designs',
      name: 'designs',
      component: () => import('../views/DesignsView.vue'),
    },
    {
      path: '/layouts',
      name: 'layouts',
      component: () => import('../views/LayoutsView.vue'),
    },
    {
      path: '/layouts/new',
      name: 'layout-new',
      component: () => import('../views/LayoutEditView.vue'),
    },
    {
      path: '/layouts/:id/edit',
      name: 'layout-edit',
      component: () => import('../views/LayoutEditView.vue'),
    },
    {
      path: '/account',
      name: 'account',
      component: () => import('../views/AccountView.vue'),
    },
    {
      path: '/settings',
      name: 'settings',
      component: () => import('../views/SettingsView.vue'),
    },
    {
      path: '/logger',
      name: 'logger',
      component: () => import('../views/LoggerView.vue'),
    },
    {
      path: '/media',
      name: 'media',
      component: () => import('../views/MediaView.vue'),
    },
    {
      path: '/matrix',
      name: 'matrix',
      component: () => import('../views/MatrixView.vue'),
    },
    {
      path: '/screens',
      name: 'screens',
      component: () => import('../views/ScreensView.vue'),
    },
    {
      path: '/screengroups',
      name: 'screengroups',
      component: () => import('../views/ScreenGroupsView.vue'),
    },
    {
      path: '/demo',
      name: 'demo',
      component: () => import('../views/DemoModeView.vue'),
    },
    {
      path: '/tour',
      name: 'tour',
      component: () => import('../views/TourView.vue'),
    },
    {
      path: '/importexport',
      name: 'importexport',
      component: () => import('../views/ImportExportView.vue'),
    },
    {
      path: '/apisources',
      name: 'apisources',
      component: () => import('../views/ApiSourcesView.vue'),
    },
    {
      path: '/plugins',
      name: 'plugins',
      component: () => import('../views/PluginsView.vue'),
    },
    {
      path: '/alerting',
      name: 'alerting',
      component: () => import('../views/AlertingView.vue'),
    },
    {
      path: '/users',
      name: 'users',
      component: () => import('../views/UsersView.vue'),
    },
    {
      // Merged into the Accounts/Groups tabs on /users.
      path: '/rights',
      redirect: '/users',
    },
  ],
})

export default router
