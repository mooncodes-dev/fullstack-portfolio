import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "초등학교 교사의 자기소개 페이지",
  description: "교사 경력과 수업 아이디어를 소개하고, 수업 주제별로 검색할 수 있다. 회원가입과 로그인으로 나만의 수업 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
