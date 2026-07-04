import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/Login.vue'),
      meta: { public: true },
    },
    {
      path: '/',
      component: () => import('@/views/AppLayout.vue'),
      children: [
        { path: '', name: 'home', component: () => import('@/views/Home.vue') },
        {
          path: 'plugin/:id',
          name: 'plugin',
          component: () => import('@/views/PluginView.vue'),
          props: true,
        },
        {
          path: 'article/:id',
          name: 'article',
          component: () => import('@/views/ArticleDetail.vue'),
          props: true,
        },
        {
          path: 'sites',
          name: 'sites',
          component: () => import('@/views/Sites.vue'),
        },
        {
          path: 'sources',
          name: 'sources',
          component: () => import('@/views/Sources.vue'),
        },
        {
          path: 'plugins',
          name: 'plugins',
          component: () => import('@/views/Plugins.vue'),
        },
        {
          path: 'games',
          name: 'games',
          component: () => import('@/views/Games.vue'),
        },
        {
          path: 'games/:id',
          name: 'game',
          component: () => import('@/views/GameView.vue'),
          props: true,
        },
        {
          path: 'settings',
          name: 'settings',
          component: () => import('@/views/Settings.vue'),
        },
        {
          path: 'explore-around',
          name: 'explore-around',
          component: () => import('@/views/ExploreAround.vue'),
        },
        {
          path: 'todos',
          name: 'todos',
          component: () => import('@/views/TodosView.vue'),
        },
        {
          path: 'embed/site/:id',
          name: 'embed-site',
          component: () => import('@/views/EmbedSite.vue'),
          props: true,
        },
        {
          path: 'backup',
          name: 'backup',
          component: () => import('@/views/Backup.vue'),
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      component: () => import('@/views/NotFound.vue'),
      meta: { public: true },
    },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
})

export default router