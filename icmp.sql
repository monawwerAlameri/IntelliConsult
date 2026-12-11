-- phpMyAdmin SQL Dump
-- version 5.2.3
-- https://www.phpmyadmin.net/
--
-- Host: 127.0.0.1
-- Generation Time: Oct 05, 2026 at 08:54 PM
-- Server version: 10.4.21-MariaDB
-- PHP Version: 8.2.30

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
START TRANSACTION;
SET time_zone = "+00:00";


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;

--
-- Database: `icmp`
--

-- --------------------------------------------------------

--
-- Table structure for table `ai_logs`
--

CREATE TABLE `ai_logs` (
  `id` int(11) NOT NULL,
  `consultation_id` int(11) DEFAULT NULL,
  `user_id` int(11) DEFAULT NULL,
  `interaction_type` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `user_message` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `ai_response` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `model_used` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `tokens_used` int(11) DEFAULT NULL,
  `cost_estimate` float DEFAULT NULL,
  `context_page` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `triage_result` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `processing_time_ms` int(11) DEFAULT NULL,
  `is_flagged` tinyint(1) DEFAULT NULL,
  `flag_reason` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Dumping data for table `ai_logs`
--

INSERT INTO `ai_logs` (`id`, `consultation_id`, `user_id`, `interaction_type`, `user_message`, `ai_response`, `model_used`, `tokens_used`, `cost_estimate`, `context_page`, `triage_result`, `processing_time_ms`, `is_flagged`, `flag_reason`, `created_at`) VALUES
(1, NULL, 2, 'assistant', 'هلا', 'مرحباً بك في منصة الاستشارات الذكية (ICMP). تم استلام استفسارك بخصوص: «هلا...». بناءً على التقييم الأولي، نوصي بجدولة جلسة مع أحد المستشارين المعتمدين في هذا التخصص لتقديم دراسة تحليلية متكاملة وخطة عمل دقيقة تناسب متطلباتكم.', 'qwen/qwen-2.5-72b-instruct (Fallback)', 120, 0, '/consultant/dashboard', NULL, 612, 0, NULL, '2026-10-04 18:33:50'),
(2, NULL, 2, 'assistant', 'ا', 'مرحباً بك في منصة الاستشارات الذكية (ICMP). تم استلام استفسارك بخصوص: «ا...». بناءً على التقييم الأولي، نوصي بجدولة جلسة مع أحد المستشارين المعتمدين في هذا التخصص لتقديم دراسة تحليلية متكاملة وخطة عمل دقيقة تناسب متطلباتكم.', 'qwen/qwen-2.5-72b-instruct (Fallback)', 120, 0, '/auth/profile', NULL, 621, 0, NULL, '2026-10-04 18:35:59'),
(3, NULL, 1, 'assistant', 'مرحباً، أنا مدير النظام وأريد ملخصاً سريعاً.', 'مرحباً بك في منصة الاستشارات الذكية (ICMP). تم استلام استفسارك بخصوص: «مرحباً، أنا مدير النظام وأريد ملخصاً سريعاً....». بناءً على التقييم الأولي، نوصي بجدولة جلسة مع أحد المستشارين المعتمدين في هذا التخصص لتقديم دراسة تحليلية متكاملة وخطة عمل دقيقة تناسب متطلباتكم.', 'qwen/qwen-2.5-72b-instruct (Fallback)', 120, 0, '/admin/dashboard', NULL, 963, 0, NULL, '2026-10-04 18:42:30'),
(4, NULL, 1, 'assistant', 'ا', 'مرحباً بك في منصة الاستشارات الذكية (ICMP). تم استلام استفسارك بخصوص: «ا...». بناءً على التقييم الأولي، نوصي بجدولة جلسة مع أحد المستشارين المعتمدين في هذا التخصص لتقديم دراسة تحليلية متكاملة وخطة عمل دقيقة تناسب متطلباتكم.', 'qwen/qwen-2.5-72b-instruct (Fallback)', 120, 0, '/admin/users', NULL, 645, 0, NULL, '2026-10-04 18:46:37'),
(5, NULL, 1, 'assistant', 'مرحبا يا مساعد', 'مرحباً بك في منصة الاستشارات الذكية (ICMP). تم استلام استفسارك بخصوص: «مرحبا يا مساعد...». بناءً على التقييم الأولي، نوصي بجدولة جلسة مع أحد المستشارين المعتمدين في هذا التخصص لتقديم دراسة تحليلية متكاملة وخطة عمل دقيقة تناسب متطلباتكم.', 'qwen/qwen-2.5-72b-instruct (Fallback)', 120, 0, '/admin/dashboard', NULL, 1364, 0, NULL, '2026-10-04 19:01:05'),
(6, NULL, 1, 'assistant', 'كم عدد المستخدمين؟', '📊 تقرير المستخدمين المباشر في المنصة:\n• إجمالي المستخدمين المسجلين: 4\n• المستشارين المعتمدين: 1\n• العملاء: 2\n• طلبات الانضمام المعلقة: 0\nيمكنك مراجعة كافة الحسابات من قائمة «المستخدمين» أو «الموافقات».', 'icmp-admin-copilot', 135, 0, '/admin/dashboard', NULL, 1147, 0, NULL, '2026-10-04 19:07:41'),
(7, NULL, 1, 'assistant', 'كم عدد المستخدمين؟', '📊 تقرير المستخدمين المباشر في المنصة:\n• إجمالي المستخدمين المسجلين: 4\n• المستشارين المعتمدين: 1\n• العملاء: 2\n• طلبات الانضمام المعلقة: 0\nيمكنك مراجعة كافة الحسابات من قائمة «المستخدمين» أو «الموافقات».', 'icmp-admin-copilot', 135, 0, '/admin/dashboard', NULL, 11993, 0, NULL, '2026-10-04 19:08:11'),
(8, NULL, 1, 'assistant', 'مرحبا', 'مرحباً بك يا مدير النظام في المساعد الذكي الإداري لـ ICMP 🛡️\nالنظام يعمل بحالة جيدة. المؤشرات السريعة:\n• المستخدمين: 4 | الاستشارات: 2 | طلبات الموافقة المعلقة: 0\nأنا جاهز لمساعدتك في استعراض بيانات المنصة، الإحصائيات، ومتابعة العمليات.', 'icmp-admin-copilot', 135, 0, '/admin/dashboard', NULL, 292, 0, NULL, '2026-10-04 19:08:11'),
(9, NULL, 1, 'assistant', 'فحص المساعد الذكي', 'مرحباً بك يا مدير النظام في المساعد الذكي الإداري لـ ICMP 🛡️\nالنظام يعمل بحالة جيدة. المؤشرات السريعة:\n• المستخدمين: 4 | الاستشارات: 2 | طلبات الموافقة المعلقة: 0\nأنا جاهز لمساعدتك في استعراض بيانات المنصة، الإحصائيات، ومتابعة العمليات.', 'icmp-admin-copilot', 135, 0, '/admin/dashboard', NULL, 1356, 0, NULL, '2026-10-04 19:11:11'),
(10, NULL, 1, 'assistant', 'ن', 'مرحباً بك يا مدير النظام في المساعد الذكي الإداري لـ ICMP 🛡️\nالنظام يعمل بحالة جيدة. المؤشرات السريعة:\n• المستخدمين: 4 | الاستشارات: 2 | طلبات الموافقة المعلقة: 0\nأنا جاهز لمساعدتك في استعراض بيانات المنصة، الإحصائيات، ومتابعة العمليات.', 'icmp-admin-copilot', 135, 0, '/admin/dashboard', NULL, 1065, 0, NULL, '2026-10-04 19:32:16'),
(11, NULL, 1, 'assistant', 'هلا', 'مرحباً بك يا مدير النظام في المساعد الذكي الإداري لـ ICMP 🛡️\nالنظام يعمل بحالة جيدة. المؤشرات السريعة:\n• المستخدمين: 4 | الاستشارات: 2 | طلبات الموافقة المعلقة: 0\nأنا جاهز لمساعدتك في استعراض بيانات المنصة، الإحصائيات، ومتابعة العمليات.', 'icmp-admin-copilot', 135, 0, '/admin/ai/settings', NULL, 535, 0, NULL, '2026-10-05 19:27:17'),
(12, NULL, 1, 'assistant', 'لخص لي استشارة قانونية', '📋 ملخص الاستشارات والنشاط الحالي:\n• إجمالي الاستشارات المسجلة: 2\n• الجلسات النشطة/المجدولة: 0\nيمكنك الاطلاع على كافة التفاصيل من صفحات «التحليلات المتقدمة» و «إدارة الاستشارات».', 'icmp-admin-copilot', 135, 0, '/admin/ai/settings', NULL, 280, 0, NULL, '2026-10-05 19:28:08'),
(13, NULL, 1, 'assistant', 'اعطيني اقتراح', 'مرحباً بك يا مدير النظام في المساعد الذكي الإداري لـ ICMP 🛡️\nالنظام يعمل بحالة جيدة. المؤشرات السريعة:\n• المستخدمين: 4 | الاستشارات: 2 | طلبات الموافقة المعلقة: 0\nأنا جاهز لمساعدتك في استعراض بيانات المنصة، الإحصائيات، ومتابعة العمليات.', 'icmp-admin-copilot', 135, 0, '/admin/ai/settings', NULL, 4621, 0, NULL, '2026-10-05 19:28:24');

-- --------------------------------------------------------

--
-- Table structure for table `appointments`
--

CREATE TABLE `appointments` (
  `id` int(11) NOT NULL,
  `consultation_id` int(11) NOT NULL,
  `consultant_id` int(11) NOT NULL,
  `client_id` int(11) NOT NULL,
  `scheduled_at` datetime NOT NULL,
  `duration_minutes` int(11) DEFAULT NULL,
  `meeting_link` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_urgent` tinyint(1) DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- --------------------------------------------------------

--
-- Table structure for table `consultant_availabilities`
--

CREATE TABLE `consultant_availabilities` (
  `id` int(11) NOT NULL,
  `consultant_id` int(11) NOT NULL,
  `day_of_week` int(11) DEFAULT NULL,
  `start_time` varchar(10) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `end_time` varchar(10) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_available` tinyint(1) DEFAULT NULL,
  `specific_date` date DEFAULT NULL,
  `created_at` datetime DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- --------------------------------------------------------

--
-- Table structure for table `consultations`
--

CREATE TABLE `consultations` (
  `id` int(11) NOT NULL,
  `client_id` int(11) NOT NULL,
  `consultant_id` int(11) DEFAULT NULL,
  `is_group` tinyint(1) DEFAULT NULL,
  `group_name` varchar(120) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `group_avatar` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `group_description` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `invite_token` varchar(64) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_by` int(11) DEFAULT NULL,
  `title` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `category` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` varchar(30) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `triage_result` varchar(30) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `priority` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `consultation_type` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_encrypted` tinyint(1) DEFAULT NULL,
  `encryption_key_hint` varchar(64) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT NULL,
  `closed_at` datetime DEFAULT NULL,
  `ai_summary` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `ai_recommendation` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Dumping data for table `consultations`
--

INSERT INTO `consultations` (`id`, `client_id`, `consultant_id`, `is_group`, `group_name`, `group_avatar`, `group_description`, `invite_token`, `created_by`, `title`, `description`, `category`, `status`, `triage_result`, `priority`, `consultation_type`, `is_encrypted`, `encryption_key_hint`, `created_at`, `updated_at`, `closed_at`, `ai_summary`, `ai_recommendation`) VALUES
(1, 1, NULL, 1, 'فريق', NULL, NULL, '-GfaNrYZMjs2Lpsjd3gn5Q', 1, 'فريق', NULL, NULL, 'active', NULL, 'normal', 'free', 1, NULL, '2026-05-07 01:30:15', '2026-10-04 18:43:52', NULL, NULL, NULL),
(2, 1, NULL, 1, 'أحمد العميل', NULL, NULL, '2pKFsFN_bcfOmYlY_y-aIQ', 1, 'أحمد العميل', NULL, NULL, 'active', NULL, 'normal', 'free', 1, NULL, '2026-05-08 02:55:46', '2026-10-04 19:31:36', NULL, NULL, NULL);

-- --------------------------------------------------------

--
-- Table structure for table `consultation_messages`
--

CREATE TABLE `consultation_messages` (
  `id` int(11) NOT NULL,
  `consultation_id` int(11) NOT NULL,
  `sender_id` int(11) DEFAULT NULL,
  `sender_type` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `content` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_ai` tinyint(1) DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  `message_type` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `file_url` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `file_name` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `file_size` int(11) DEFAULT NULL,
  `file_mime` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `duration` float DEFAULT NULL,
  `reply_to_id` int(11) DEFAULT NULL,
  `is_read` tinyint(1) DEFAULT NULL,
  `read_at` datetime DEFAULT NULL,
  `is_deleted` tinyint(1) DEFAULT NULL,
  `edited_at` datetime DEFAULT NULL,
  `reactions` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_pinned` tinyint(1) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Dumping data for table `consultation_messages`
--

INSERT INTO `consultation_messages` (`id`, `consultation_id`, `sender_id`, `sender_type`, `content`, `is_ai`, `created_at`, `message_type`, `file_url`, `file_name`, `file_size`, `file_mime`, `duration`, `reply_to_id`, `is_read`, `read_at`, `is_deleted`, `edited_at`, `reactions`, `is_pinned`) VALUES
(1, 1, 1, 'admin', 'هلا', 0, '2026-05-07 01:30:23', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 1, '2026-05-07 19:31:31', 0, NULL, NULL, 0),
(2, 1, 1, 'admin', 'متى يمكننا الاجتماع؟', 0, '2026-05-07 13:49:11', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 1, '2026-05-07 19:31:31', 0, NULL, NULL, 0),
(3, 1, 3, 'client', 'غداً الساعة 10 صباحاً مناسب', 0, '2026-05-07 20:34:48', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 1, '2026-05-07 20:35:51', 0, NULL, NULL, 0),
(4, 1, 1, 'admin', 'حسناً، أوافق', 0, '2026-05-08 02:54:39', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 0, NULL, 0, NULL, NULL, 1),
(5, 2, 1, 'admin', 'أهلاً وسهلاً، كيف يمكنني مساعدتك؟', 0, '2026-05-08 02:56:24', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 1, '2026-10-04 18:34:02', 0, NULL, NULL, 1),
(6, 1, 1, 'admin', 'تسسس', 0, '2026-05-08 03:00:05', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 0, NULL, 0, NULL, NULL, 0),
(7, 2, 1, 'admin', 'هل يمكنك توضيح أكثر؟', 0, '2026-10-04 16:12:06', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 1, '2026-10-04 18:34:02', 0, NULL, NULL, 0),
(8, 2, 1, 'admin', 'متى يمكننا الاجتماع؟', 0, '2026-10-04 17:18:44', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 1, '2026-10-04 18:34:02', 0, NULL, NULL, 0),
(9, 1, 1, 'admin', 'حسناً، أوافق', 0, '2026-10-04 18:25:23', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 0, NULL, 0, NULL, NULL, 0),
(10, 2, 2, 'consultant', 'غداً الساعة 10 صباحاً مناسب', 0, '2026-10-04 18:34:06', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 1, '2026-10-04 18:37:09', 0, NULL, NULL, 0),
(11, 2, 2, 'consultant', 'غداً الساعة 10 صباحاً مناسب', 0, '2026-10-04 18:34:55', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 1, '2026-10-04 18:37:09', 0, NULL, NULL, 0),
(12, 1, 1, 'admin', 'حسناً، أوافق', 0, '2026-10-04 18:43:48', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 0, NULL, 0, NULL, NULL, 0),
(13, 1, 1, 'admin', 'شكراً على تواصلك، سأرد في أقرب وقت.', 0, '2026-10-04 18:43:52', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 0, NULL, 0, NULL, NULL, 0),
(14, 2, 1, 'admin', 'حسناً، أوافق', 0, '2026-10-04 19:31:36', 'text', NULL, NULL, NULL, NULL, NULL, NULL, 1, '2026-10-05 19:04:30', 0, NULL, NULL, 0);

-- --------------------------------------------------------

--
-- Table structure for table `consultation_participants`
--

CREATE TABLE `consultation_participants` (
  `id` int(11) NOT NULL,
  `consultation_id` int(11) NOT NULL,
  `user_id` int(11) NOT NULL,
  `role` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `joined_at` datetime DEFAULT NULL,
  `last_read_at` datetime DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Dumping data for table `consultation_participants`
--

INSERT INTO `consultation_participants` (`id`, `consultation_id`, `user_id`, `role`, `joined_at`, `last_read_at`) VALUES
(1, 1, 1, 'admin', '2026-05-07 01:30:15', NULL),
(2, 1, 3, 'member', '2026-05-07 01:30:15', NULL),
(3, 2, 1, 'admin', '2026-05-08 02:55:46', NULL),
(4, 2, 2, 'member', '2026-05-08 02:55:46', NULL),
(5, 2, 3, 'member', '2026-05-08 02:55:46', NULL);

-- --------------------------------------------------------

--
-- Table structure for table `conversation_prefs`
--

CREATE TABLE `conversation_prefs` (
  `id` int(11) NOT NULL,
  `user_id` int(11) NOT NULL,
  `consultation_id` int(11) NOT NULL,
  `is_muted` tinyint(1) DEFAULT NULL,
  `is_pinned` tinyint(1) DEFAULT NULL,
  `wallpaper` varchar(40) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `auto_translate` varchar(8) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `archived` tinyint(1) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- --------------------------------------------------------

--
-- Table structure for table `payments`
--

CREATE TABLE `payments` (
  `id` int(11) NOT NULL,
  `consultation_id` int(11) NOT NULL,
  `user_id` int(11) NOT NULL,
  `amount` float NOT NULL,
  `currency` varchar(5) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `payment_method` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `transaction_id` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `gateway` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `gateway_response` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `paid_at` datetime DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- --------------------------------------------------------

--
-- Table structure for table `reports`
--

CREATE TABLE `reports` (
  `id` int(11) NOT NULL,
  `consultation_id` int(11) NOT NULL,
  `consultant_id` int(11) NOT NULL,
  `client_id` int(11) NOT NULL,
  `title` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `summary` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `recommendations` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `next_steps` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `pdf_path` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_sent_to_client` tinyint(1) DEFAULT NULL,
  `sent_at` datetime DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Dumping data for table `reports`
--

INSERT INTO `reports` (`id`, `consultation_id`, `consultant_id`, `client_id`, `title`, `summary`, `recommendations`, `next_steps`, `pdf_path`, `is_sent_to_client`, `sent_at`, `created_at`, `updated_at`) VALUES
(1, 1, 1, 1, 'تقرير استشاري تجريبي', 'تمت مناقشة متطلبات الاستشارة بنجاح.', '1. تطبيق التحسينات\n2. المتابعة الدورية', 'جدولة موعد قادم', NULL, 0, NULL, '2026-10-04 17:13:47', '2026-10-04 17:13:47');

-- --------------------------------------------------------

--
-- Table structure for table `starred_messages`
--

CREATE TABLE `starred_messages` (
  `id` int(11) NOT NULL,
  `user_id` int(11) NOT NULL,
  `message_id` int(11) NOT NULL,
  `created_at` datetime DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- --------------------------------------------------------

--
-- Table structure for table `system_settings`
--

CREATE TABLE `system_settings` (
  `id` int(11) NOT NULL,
  `key` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `value` text COLLATE utf8mb4_unicode_ci NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Dumping data for table `system_settings`
--

INSERT INTO `system_settings` (`id`, `key`, `value`) VALUES
(1, 'ai_provider', 'openrouter'),
(2, 'ai_api_key', 'YOUR_OPENROUTER_API_KEY'),
(3, 'ai_model', 'qwen/qwen-2.5-72b-instruct'),
(4, 'ai_temperature', '0.7'),
(5, 'ai_max_tokens', '4000'),
(6, 'theme', 'rose');

-- --------------------------------------------------------

--
-- Table structure for table `users`
--

CREATE TABLE `users` (
  `id` int(11) NOT NULL,
  `name` varchar(120) COLLATE utf8mb4_unicode_ci NOT NULL,
  `email` varchar(120) COLLATE utf8mb4_unicode_ci NOT NULL,
  `password_hash` varchar(256) COLLATE utf8mb4_unicode_ci NOT NULL,
  `role` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `is_active` tinyint(1) DEFAULT NULL,
  `is_approved` tinyint(1) DEFAULT NULL,
  `phone` varchar(30) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `avatar` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `language` varchar(5) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  `last_login` datetime DEFAULT NULL,
  `specialty` varchar(120) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `bio` text COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `hourly_rate` float DEFAULT NULL,
  `years_experience` int(11) DEFAULT NULL,
  `rating` float DEFAULT NULL,
  `total_consultations` int(11) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Dumping data for table `users`
--

INSERT INTO `users` (`id`, `name`, `email`, `password_hash`, `role`, `is_active`, `is_approved`, `phone`, `avatar`, `language`, `created_at`, `last_login`, `specialty`, `bio`, `hourly_rate`, `years_experience`, `rating`, `total_consultations`) VALUES
(1, 'مدير النظام', 'admin@icmp.com', 'scrypt:32768:8:1$OfCoVUcwJgJQ5Bgs$54e310046f3f03ef51121b48000d8795902574ecf65957d0d70059df5018aafb51c127fefb3f5781a905deb71793b62f1098d3f9a0ba7a53a595f0746e663fdb', 'admin', 1, 1, '+966500000000', NULL, 'ar', '2026-05-06 14:43:04', '2026-10-05 19:21:21', NULL, NULL, 0, 0, 0, 0),
(2, 'محمد الاستشاري', 'consultant@icmp.com', 'scrypt:32768:8:1$FeoPz0lsBsTMnUae$98501c3c36131a1be2514f7271ee6f4b5e8f9826b251837fea827f2cf4da25f7e031b0a5d592a5a172cd1d2fb3baf15ce42ae367840eb4e6f6959844d7208811', 'consultant', 1, 1, '+966511111111', NULL, 'ar', '2026-05-06 14:43:04', '2026-10-05 19:04:19', 'القانون التجاري', 'خبرة 10 سنوات في القانون التجاري والعقود', 200, 0, 0, 0),
(3, 'أحمد العميل', 'client@icmp.com', 'scrypt:32768:8:1$44AFqWJpNNoV3b28$b1dbbf3e82d129e31224d25d90ca3f5332c64bfcd6e86bb1cd3d1881413a63b2fa2d1e8c3a9f9c427d9d1c65fd5aa30b51873144b0b6d8a38c6183817a22cb56', 'client', 1, 1, '+966522222222', '/static/uploads/avatars/c50614fe5bae4970b6f79a378f8e0427.png', 'ar', '2026-05-06 14:43:04', '2026-05-07 19:26:49', NULL, NULL, 0, 0, 0, 0),
(4, 'مستخدم تجريبي جديد', 'newuser_975cb7@example.com', 'scrypt:32768:8:1$RYvguSBlvjSlFwKF$4587da9b5c84799b8e577b5d3c4b009808b3275ab66ae0e77c235b1aad77ac2f6c53e4d83faeb880ac4372ecd3f07fe24e4be6b9ee98f4a8ab180ef49994dfdc', 'client', 1, 1, '0551234567', NULL, 'ar', '2026-10-04 17:12:48', NULL, NULL, NULL, 0, 0, 0, 0);

--
-- Indexes for dumped tables
--

--
-- Indexes for table `ai_logs`
--
ALTER TABLE `ai_logs`
  ADD PRIMARY KEY (`id`),
  ADD KEY `consultation_id` (`consultation_id`),
  ADD KEY `user_id` (`user_id`);

--
-- Indexes for table `appointments`
--
ALTER TABLE `appointments`
  ADD PRIMARY KEY (`id`),
  ADD KEY `consultation_id` (`consultation_id`),
  ADD KEY `consultant_id` (`consultant_id`),
  ADD KEY `client_id` (`client_id`);

--
-- Indexes for table `consultant_availabilities`
--
ALTER TABLE `consultant_availabilities`
  ADD PRIMARY KEY (`id`),
  ADD KEY `consultant_id` (`consultant_id`);

--
-- Indexes for table `consultations`
--
ALTER TABLE `consultations`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `ix_consultations_invite_token` (`invite_token`),
  ADD KEY `client_id` (`client_id`),
  ADD KEY `consultant_id` (`consultant_id`),
  ADD KEY `created_by` (`created_by`);

--
-- Indexes for table `consultation_messages`
--
ALTER TABLE `consultation_messages`
  ADD PRIMARY KEY (`id`),
  ADD KEY `consultation_id` (`consultation_id`),
  ADD KEY `sender_id` (`sender_id`),
  ADD KEY `reply_to_id` (`reply_to_id`);

--
-- Indexes for table `consultation_participants`
--
ALTER TABLE `consultation_participants`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uq_part_consult_user` (`consultation_id`,`user_id`),
  ADD KEY `ix_consultation_participants_user_id` (`user_id`),
  ADD KEY `ix_consultation_participants_consultation_id` (`consultation_id`);

--
-- Indexes for table `conversation_prefs`
--
ALTER TABLE `conversation_prefs`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uq_pref_user_consult` (`user_id`,`consultation_id`),
  ADD KEY `ix_conversation_prefs_user_id` (`user_id`),
  ADD KEY `ix_conversation_prefs_consultation_id` (`consultation_id`);

--
-- Indexes for table `payments`
--
ALTER TABLE `payments`
  ADD PRIMARY KEY (`id`),
  ADD KEY `consultation_id` (`consultation_id`),
  ADD KEY `user_id` (`user_id`);

--
-- Indexes for table `reports`
--
ALTER TABLE `reports`
  ADD PRIMARY KEY (`id`),
  ADD KEY `consultation_id` (`consultation_id`),
  ADD KEY `consultant_id` (`consultant_id`),
  ADD KEY `client_id` (`client_id`);

--
-- Indexes for table `starred_messages`
--
ALTER TABLE `starred_messages`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uq_star_user_msg` (`user_id`,`message_id`),
  ADD KEY `ix_starred_messages_user_id` (`user_id`),
  ADD KEY `ix_starred_messages_message_id` (`message_id`);

--
-- Indexes for table `system_settings`
--
ALTER TABLE `system_settings`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `ix_system_settings_key` (`key`);

--
-- Indexes for table `users`
--
ALTER TABLE `users`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `ix_users_email` (`email`);

--
-- AUTO_INCREMENT for dumped tables
--

--
-- AUTO_INCREMENT for table `ai_logs`
--
ALTER TABLE `ai_logs`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=14;

--
-- AUTO_INCREMENT for table `appointments`
--
ALTER TABLE `appointments`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT for table `consultant_availabilities`
--
ALTER TABLE `consultant_availabilities`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT for table `consultations`
--
ALTER TABLE `consultations`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=3;

--
-- AUTO_INCREMENT for table `consultation_messages`
--
ALTER TABLE `consultation_messages`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=15;

--
-- AUTO_INCREMENT for table `consultation_participants`
--
ALTER TABLE `consultation_participants`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=6;

--
-- AUTO_INCREMENT for table `conversation_prefs`
--
ALTER TABLE `conversation_prefs`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT for table `payments`
--
ALTER TABLE `payments`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT for table `reports`
--
ALTER TABLE `reports`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=2;

--
-- AUTO_INCREMENT for table `starred_messages`
--
ALTER TABLE `starred_messages`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT for table `system_settings`
--
ALTER TABLE `system_settings`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=7;

--
-- AUTO_INCREMENT for table `users`
--
ALTER TABLE `users`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=5;

--
-- Constraints for dumped tables
--

--
-- Constraints for table `ai_logs`
--
ALTER TABLE `ai_logs`
  ADD CONSTRAINT `ai_logs_ibfk_1` FOREIGN KEY (`consultation_id`) REFERENCES `consultations` (`id`),
  ADD CONSTRAINT `ai_logs_ibfk_2` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`);

--
-- Constraints for table `appointments`
--
ALTER TABLE `appointments`
  ADD CONSTRAINT `appointments_ibfk_1` FOREIGN KEY (`consultation_id`) REFERENCES `consultations` (`id`),
  ADD CONSTRAINT `appointments_ibfk_2` FOREIGN KEY (`consultant_id`) REFERENCES `users` (`id`),
  ADD CONSTRAINT `appointments_ibfk_3` FOREIGN KEY (`client_id`) REFERENCES `users` (`id`);

--
-- Constraints for table `consultant_availabilities`
--
ALTER TABLE `consultant_availabilities`
  ADD CONSTRAINT `consultant_availabilities_ibfk_1` FOREIGN KEY (`consultant_id`) REFERENCES `users` (`id`);

--
-- Constraints for table `consultations`
--
ALTER TABLE `consultations`
  ADD CONSTRAINT `consultations_ibfk_1` FOREIGN KEY (`client_id`) REFERENCES `users` (`id`),
  ADD CONSTRAINT `consultations_ibfk_2` FOREIGN KEY (`consultant_id`) REFERENCES `users` (`id`),
  ADD CONSTRAINT `consultations_ibfk_3` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`);

--
-- Constraints for table `consultation_messages`
--
ALTER TABLE `consultation_messages`
  ADD CONSTRAINT `consultation_messages_ibfk_1` FOREIGN KEY (`consultation_id`) REFERENCES `consultations` (`id`),
  ADD CONSTRAINT `consultation_messages_ibfk_2` FOREIGN KEY (`sender_id`) REFERENCES `users` (`id`),
  ADD CONSTRAINT `consultation_messages_ibfk_3` FOREIGN KEY (`reply_to_id`) REFERENCES `consultation_messages` (`id`);

--
-- Constraints for table `consultation_participants`
--
ALTER TABLE `consultation_participants`
  ADD CONSTRAINT `consultation_participants_ibfk_1` FOREIGN KEY (`consultation_id`) REFERENCES `consultations` (`id`) ON DELETE CASCADE,
  ADD CONSTRAINT `consultation_participants_ibfk_2` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`);

--
-- Constraints for table `conversation_prefs`
--
ALTER TABLE `conversation_prefs`
  ADD CONSTRAINT `conversation_prefs_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`),
  ADD CONSTRAINT `conversation_prefs_ibfk_2` FOREIGN KEY (`consultation_id`) REFERENCES `consultations` (`id`) ON DELETE CASCADE;

--
-- Constraints for table `payments`
--
ALTER TABLE `payments`
  ADD CONSTRAINT `payments_ibfk_1` FOREIGN KEY (`consultation_id`) REFERENCES `consultations` (`id`),
  ADD CONSTRAINT `payments_ibfk_2` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`);

--
-- Constraints for table `reports`
--
ALTER TABLE `reports`
  ADD CONSTRAINT `reports_ibfk_1` FOREIGN KEY (`consultation_id`) REFERENCES `consultations` (`id`),
  ADD CONSTRAINT `reports_ibfk_2` FOREIGN KEY (`consultant_id`) REFERENCES `users` (`id`),
  ADD CONSTRAINT `reports_ibfk_3` FOREIGN KEY (`client_id`) REFERENCES `users` (`id`);

--
-- Constraints for table `starred_messages`
--
ALTER TABLE `starred_messages`
  ADD CONSTRAINT `starred_messages_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`),
  ADD CONSTRAINT `starred_messages_ibfk_2` FOREIGN KEY (`message_id`) REFERENCES `consultation_messages` (`id`) ON DELETE CASCADE;
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
