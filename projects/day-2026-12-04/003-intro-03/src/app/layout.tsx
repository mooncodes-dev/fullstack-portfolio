import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "교환학생의 자기소개 페이지",
  description: "교환학생의 해외 생활과 학교 이야기를 소개하고, 도시 이름으로 소개글을 검색할 수 있다. 회원가입과 로그인으로 나만의 유학 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
