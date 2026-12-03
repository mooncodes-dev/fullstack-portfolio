import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 독서 노트 블로그",
  description: "읽은 책의 독서 노트와 감상을 블로그에 쓰고, 책 제목으로 글을 검색할 수 있다. 회원가입과 로그인으로 나만의 독서 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
