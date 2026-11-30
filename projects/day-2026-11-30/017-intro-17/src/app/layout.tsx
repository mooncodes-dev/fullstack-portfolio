import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 와인 셀러 소개 페이지",
  description: "모은 와인과 숙성 기록을 소개하고, 와인 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 셀러 목록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
