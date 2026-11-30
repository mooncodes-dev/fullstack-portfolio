import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "두유 활용 레시피 사이트",
  description: "두유로 만드는 음료와 요리를 모으고, 두유 사진을 파일로 업로드할 수 있다. 방문자가 레시피에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
