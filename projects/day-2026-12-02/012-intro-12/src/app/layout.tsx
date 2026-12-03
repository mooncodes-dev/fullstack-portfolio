import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 도예 도전 소개 페이지",
  description: "도예 도전 과정과 만든 도자기를 소개하고, 도자기 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 도예 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
