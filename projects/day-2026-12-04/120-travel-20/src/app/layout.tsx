import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "세계의 다리 여행 일지 사이트",
  description: "여러 사람의 세계 다리 여행 일지를 한곳에 모으고, 다리 이름으로 일지를 검색할 수 있다. 관리자가 일지를 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
