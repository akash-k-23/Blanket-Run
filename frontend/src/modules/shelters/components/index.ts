// Member 3 – Reusable UI Foundation exports
export {
  Button,
  buttonClasses,
  type ButtonProps,
  type ButtonVariant,
  type ButtonSize,
} from "./ui/Button";
export { PrimaryButton, type PrimaryButtonProps } from "./ui/PrimaryButton";
export {
  SecondaryButton,
  type SecondaryButtonProps,
} from "./ui/SecondaryButton";
export {
  DashboardCard,
  type DashboardCardProps,
} from "./ui/DashboardCard";
export { StatCard, type StatCardProps, type StatCardAccent } from "./ui/StatCard";
export {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
  type CardProps,
} from "./ui/Card";
export {
  StatusBadge,
  RequirementStatusBadge,
  FreshnessBadge,
  VerificationBadge,
  type StatusBadgeProps,
  type BadgeTone,
  type BadgeSize,
} from "./ui/StatusBadge";
export { UrgencyBadge, type UrgencyBadgeProps } from "./ui/UrgencyBadge";
export { PageHeader, type PageHeaderProps } from "./ui/PageHeader";
export {
  LoadingState,
  Skeleton,
  SkeletonStatCard,
  SkeletonList,
  type LoadingStateProps,
} from "./ui/LoadingState";
export { EmptyState, type EmptyStateProps } from "./ui/EmptyState";
export {
  StaleWeatherBanner,
  type StaleWeatherBannerProps,
} from "./ui/StaleWeatherBanner";
export { ErrorBanner, type ErrorBannerProps } from "./ui/ErrorBanner";
export {
  WeatherProvenanceBanner,
  type WeatherProvenanceBannerProps,
} from "./ui/WeatherProvenanceBanner";

// Layout exports
export { BrandMark, type BrandMarkProps } from "./layout/BrandMark";
export {
  NotificationDropdown,
  type NotificationDropdownProps,
} from "./layout/NotificationDropdown";
export {
  UserProfileMenu,
  type UserProfileMenuProps,
} from "./layout/UserProfileMenu";
export { ShelterMobileNav } from "./layout/ShelterMobileNav";
export { ShelterSidebar, type ShelterSidebarProps } from "./layout/ShelterSidebar";
export { ShelterHeader, type ShelterHeaderProps } from "./layout/ShelterHeader";
export { ShelterLayout } from "./layout/ShelterLayout";

// Dashboard section exports (Phase 2)
export {
  ColdNightAlertCard,
  type ColdNightAlertCardProps,
} from "./dashboard/ColdNightAlertCard";
export {
  RequirementOverviewCard,
  type RequirementOverviewCardProps,
} from "./dashboard/RequirementOverviewCard";
export {
  UrgentRequirementsSection,
  type UrgentRequirementsSectionProps,
} from "./dashboard/UrgentRequirementsSection";
export {
  WeatherStatusSummaryCard,
  type WeatherStatusSummaryCardProps,
} from "./dashboard/WeatherStatusSummaryCard";
export {
  RecentActivityCard,
  type RecentActivityCardProps,
} from "./dashboard/RecentActivityCard";

// Requirements management exports (Phase 3)
export {
  RequirementsStats,
  type RequirementsStatsProps,
} from "./requirements/RequirementsStats";
export {
  RequirementsFilters,
  type RequirementsFiltersProps,
  type CategoryTab,
  type SortOption,
} from "./requirements/RequirementsFilters";
export {
  RequirementsTable,
  type RequirementsTableProps,
} from "./requirements/RequirementsTable";
export {
  RequirementCard,
  type RequirementCardProps,
} from "./requirements/RequirementCard";
export {
  CreateRequirementModal,
  type CreateRequirementModalProps,
  type CreateRequirementPayload,
} from "./requirements/CreateRequirementModal";
export {
  EditRequirementModal,
  type EditRequirementModalProps,
  type EditRequirementPayload,
} from "./requirements/EditRequirementModal";
export {
  RequirementDetailsDrawer,
  type RequirementDetailsDrawerProps,
} from "./requirements/RequirementDetailsDrawer";
export {
  DeleteRequirementDialog,
  type DeleteRequirementDialogProps,
} from "./requirements/DeleteRequirementDialog";
export {
  ReqUrgencyBadge,
  ReqStatusBadge,
  FulfilmentBar,
} from "./requirements/RequirementsBadges";

// Cold-Night Weather Monitor exports (Phase 4)
export {
  WeatherOverviewCard,
  type WeatherOverviewCardProps,
} from "./weather/WeatherOverviewCard";
export {
  ColdNightRiskCard,
  type ColdNightRiskCardProps,
} from "./weather/ColdNightRiskCard";
export {
  SevenDayForecast,
  type SevenDayForecastProps,
} from "./weather/SevenDayForecast";
export {
  TemperatureTrendChart,
  type TemperatureTrendChartProps,
} from "./weather/TemperatureTrendChart";
export {
  WeatherAlertsList,
  type WeatherAlertsListProps,
} from "./weather/WeatherAlertsList";
export {
  WeatherDataHealthCard,
  type WeatherDataHealthCardProps,
} from "./weather/WeatherDataHealthCard";
export {
  ResourcePreparednessCard,
  type ResourcePreparednessCardProps,
} from "./weather/ResourcePreparednessCard";

// Priority Feed exports (Phase 5)
export {
  PrioritySummaryCards,
  type PrioritySummaryCardsProps,
} from "./priority/PrioritySummaryCards";
export {
  PriorityFeedFilters,
  type PriorityFeedFiltersProps,
  type PriorityCategoryTab,
  type PriorityReadFilter,
  type PrioritySortOption,
} from "./priority/PriorityFeedFilters";
export {
  PriorityFeedCard,
  type PriorityFeedCardProps,
} from "./priority/PriorityFeedCard";
export {
  PriorityFeedList,
  type PriorityFeedListProps,
} from "./priority/PriorityFeedList";
export {
  PriorityDetailsDrawer,
  type PriorityDetailsDrawerProps,
} from "./priority/PriorityDetailsDrawer";

// Weather History exports (Phase 6)
export {
  WeatherHistorySummaryCards,
  type WeatherHistorySummaryCardsProps,
} from "./weather-history/WeatherHistorySummaryCards";
export {
  WeatherHistoryFilters,
  type WeatherHistoryFiltersProps,
  type DateRangePreset,
} from "./weather-history/WeatherHistoryFilters";
export {
  WeatherHistoryChart,
  type WeatherHistoryChartProps,
} from "./weather-history/WeatherHistoryChart";
export {
  WeatherHistoryTable,
  type WeatherHistoryTableProps,
} from "./weather-history/WeatherHistoryTable";
export {
  WeatherHistoryRecordCard,
  type WeatherHistoryRecordCardProps,
} from "./weather-history/WeatherHistoryRecordCard";
export {
  WeatherHistoryDetailsDrawer,
  type WeatherHistoryDetailsDrawerProps,
} from "./weather-history/WeatherHistoryDetailsDrawer";
export {
  WeatherHistoryInsights,
  type WeatherHistoryInsightsProps,
} from "./weather-history/WeatherHistoryInsights";
