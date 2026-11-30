import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "영월 별마로 천문대 여행 페이지",
  description: "영월 천문대의 별 관측과 체험을 기록하고, 회원가입과 로그인으로 나만의 여행 기록을 관리할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
