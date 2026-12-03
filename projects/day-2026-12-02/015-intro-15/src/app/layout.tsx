import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 주말 베이킹 소개 페이지",
  description: "홈베이킹 기록과 만든 빵·과자를 소개하고, 메뉴 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 베이킹 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
