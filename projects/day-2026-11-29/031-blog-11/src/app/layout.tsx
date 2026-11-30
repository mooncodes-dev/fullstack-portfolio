import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 와인 테이스팅 기록 블로그",
  description: "마셔본 와인과 테이스팅 노트를 기록하고, 회원가입과 로그인으로 나만의 테이스팅 글을 관리할 수 있다. 와인 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
